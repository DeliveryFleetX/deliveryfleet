"""Batch-one SAM-TP Tiny forward pass. Only the encoder differs between modes."""

import json
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import numpy as np

from .kernels import max_pool, pooled_attention, postprocess, preprocess, projection


def _pool(x):
    n, h, w, c = x.shape
    return mx.max(x.reshape(n, h // 2, 2, w // 2, 2, c), axis=(2, 4))


def _attention(q, k, v):
    return mx.fast.scaled_dot_product_attention(q, k, v, scale=q.shape[-1] ** -0.5)


def _partition(x, win):
    if win == 0:
        return x
    n, h, w, c = x.shape
    ph, pw = (-h) % win, (-w) % win
    if ph or pw:
        x = mx.pad(x, [(0, 0), (0, ph), (0, pw), (0, 0)])
    return (
        x.reshape(n, (h + ph) // win, win, (w + pw) // win, win, c)
        .transpose(0, 1, 3, 2, 4, 5)
        .reshape(-1, win, win, c)
    )


def _unpartition(x, win, h, w):
    if win == 0:
        return x
    hp, wp = h + (-h) % win, w + (-w) % win
    x = x.reshape(1, hp // win, wp // win, win, win, -1).transpose(0, 1, 3, 2, 4, 5)
    return x.reshape(1, hp, wp, -1)[:, :h, :w]


class Genie:
    """MLX runtime for weights produced by metal_encoder.prepare."""

    def __init__(self, path: Path, *, optimized=True):
        self.w, metadata = mx.load(str(path), return_metadata=True)
        self.cfg = json.loads(metadata["config"])
        if self.cfg["format"] != "genie-tiny-1" or mx.default_device() != mx.gpu:
            raise ValueError("Expected GeNIE Tiny weights and an Apple GPU")
        self.optimized = optimized
        mx.eval(self.w)
        self.forward = mx.compile(lambda x: self.decode(*self.encode(x)))

    def _linear(self, x, key, tile=None, **kwargs):
        weight = self.w[key + ".weight"]
        bias = self.w[key + ".bias"]
        if tile is not None:
            return projection(x, weight, bias, tile, **kwargs)
        return mx.addmm(bias, x, weight.T)

    def _norm(self, x, key, epsilon):
        return mx.fast.layer_norm(
            x, self.w[key + ".weight"], self.w[key + ".bias"], self.cfg[epsilon]
        )

    def _image_attention(self, p, idx):
        if self.optimized and idx == 3:
            return pooled_attention(p)
        n, side, _, _ = p.shape
        heads = self.cfg["heads"][idx]
        qkv = p.reshape(n, side * side, 3, heads, 96)
        q, k, v = (qkv[:, :, t] for t in range(3))
        if self.cfg["pool"][idx]:
            if self.optimized:
                q = max_pool(p, 3)
            else:
                q = _pool(q.reshape(n, side, side, -1))
            side //= 2
            q = q.reshape(n, side * side, heads, 96)
        x = _attention(q.swapaxes(1, 2), k.swapaxes(1, 2), v.swapaxes(1, 2))
        return x.swapaxes(1, 2).reshape(n, side, side, -1)

    def _block(self, x, idx):
        prefix = f"blocks.{idx}."
        win = self.cfg["windows"][idx]
        down = self.cfg["pool"][idx]
        h, w = x.shape[1:3]
        skip = x
        x = self._norm(x, prefix + "norm1", "encoder_eps")
        if down:
            skip = (max_pool if self.optimized else _pool)(self._linear(x, prefix + "proj"))
        x = _partition(x, win)
        # Selected on real M6 activations. The other shapes favor MLX's own GEMM.
        qkv_tile = {1: (64, 64, 4), 3: (32, 32, 1)}.get(idx) if self.optimized else None
        p = self._linear(x, prefix + "attn.qkv", qkv_tile)
        x = self._image_attention(p, idx)
        if down:
            win, h, w = win // 2, h // 2, w // 2
        key = prefix + "attn.proj"
        # A per-token projection commutes with removing padded tokens. This
        # avoids projecting padding, preserving all keys inside attention.
        if self.optimized and idx in (0, 4, 6, 8, 10, 11):
            x = _unpartition(x, win, h, w)
            if idx == 0:
                x = self._linear(x, key, (32, 96, 1), skip=skip)
            else:
                x = skip + self._linear(x, key)
        else:
            x = skip + _unpartition(self._linear(x, key), win, h, w)
        h = self._norm(x, prefix + "norm2", "encoder_eps")
        first = prefix + "mlp.layers.0"
        second = prefix + "mlp.layers.1"
        tile = {96: (32, 32, 1), 192: (32, 32, 1), 384: (64, 128, 4)}.get(h.shape[-1])
        if self.optimized and tile:
            z = self._linear(h, first, tile, gelu=True)
        else:
            z = nn.gelu(self._linear(h, first))
        if self.optimized and idx == 0:
            return self._linear(z, second, (32, 32, 1), skip=x)
        return x + self._linear(z, second)

    def encode(self, x):
        w = self.w
        x = mx.conv2d(x, w["patch"], stride=4, padding=3) + w["patch_bias"] + w["position"]
        stages = []
        for idx in range(12):
            x = self._block(x, idx)
            if idx in self.cfg["stage_ends"]:
                stages.append(x)
        c0, c1, c2, c3 = [self._linear(s, f"neck.{i}") for i, s in enumerate(stages)]
        c2 = c2 + mx.repeat(mx.repeat(c3, 2, axis=1), 2, axis=2)
        return c0, c1, c2 + w["no_memory"]

    def _decoder_attn(self, q, k, v, key):
        heads = self.cfg["decoder_heads"]

        def proj(x, name):
            z = self._linear(x, key + "." + name + "_proj")
            return z.reshape(1, z.shape[1], heads, -1).swapaxes(1, 2)

        z = _attention(proj(q, "q"), proj(k, "k"), proj(v, "v"))
        return self._linear(z.swapaxes(1, 2).reshape(1, q.shape[1], -1), key + ".out_proj")

    def _relu_mlp(self, x, key, depth):
        for i in range(depth):
            x = self._linear(x, key + ".layers." + str(i))
            if i < depth - 1:
                x = nn.relu(x)
        return x

    def _up(self, x, idx):
        # Each spatial token writes one disjoint 2x2 output tile.
        n, h, w, _ = x.shape
        y = (x @ self.w[f"up.{idx}"].T).reshape(n, h, w, 2, 2, -1).swapaxes(2, 3)
        return y.reshape(n, h * 2, w * 2, -1) + self.w[f"decoder.output_upscaling.{idx}.bias"]

    def decode(self, c0, c1, c2):
        """Two-way transformer, high-resolution features and stable mask selection."""
        tokens = self.w["tokens"]
        pos = self.w["image_pe"]
        q = tokens
        k = (c2 + self.w["dense"]).reshape(1, 4096, 256)
        att = self._decoder_attn

        def norm(x, key):
            return self._norm(x, key, "decoder_eps")

        tr = "decoder.transformer."
        for i in range(2):
            key = tr + f"layers.{i}."
            if i == 0:
                q = att(q, q, q, key + "self_attn")
            else:
                qp = q + tokens
                q = q + att(qp, qp, q, key + "self_attn")
            q = norm(q, key + "norm1")
            q = norm(
                q + att(q + tokens, k + pos, k, key + "cross_attn_token_to_image"), key + "norm2"
            )
            q = norm(q + self._relu_mlp(q, key + "mlp", 2), key + "norm3")
            k = norm(
                k + att(k + pos, q + tokens, q, key + "cross_attn_image_to_token"), key + "norm4"
            )
        hs = norm(
            q + att(q + tokens, k + pos, k, tr + "final_attn_token_to_image"),
            tr + "norm_final_attn",
        )
        x = k.reshape(1, 64, 64, 256)
        x = nn.gelu(self._norm(self._up(x, 0) + c1, "decoder.output_upscaling.1", "up_eps"))
        x = nn.gelu(self._up(x, 3) + c0)
        coeff = mx.stack(
            [
                self._relu_mlp(hs[:, 1 + i], f"decoder.output_hypernetworks_mlps.{i}", 3)
                for i in range(4)
            ],
            axis=1,
        )
        masks = (coeff @ x.reshape(1, -1, 32).swapaxes(1, 2)).reshape(4, 256, 256)
        mask = masks[0]
        if self.cfg["dynamic"]:
            quality = mx.sigmoid(self._relu_mlp(hs[:, 0], "decoder.iou_prediction_head", 3))
            delta = self.cfg["delta"]
            a = (mask > delta).sum().astype(mx.float32)
            u = (mask > -delta).sum().astype(mx.float32)
            stable = mx.where(u > 0, a / mx.maximum(u, 1), 1.0) >= self.cfg["threshold"]
            sel = mx.argmax(quality[0, 1:]).astype(mx.int32) + 1
            mask = mx.where(stable, mask, mx.take(masks, sel, axis=0))
        return mask.astype(mx.float32)

    def maps(self, rgb):
        return postprocess(self.forward(preprocess(rgb, self.w)), rgb.shape[:2])

    def predict(self, rgb):
        full, native = self.maps(rgb)
        mx.eval(full, native)
        return np.asarray(full), np.asarray(native)
