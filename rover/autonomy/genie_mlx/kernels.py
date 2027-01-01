"""Custom Metal kernels for the FP16 GeNIE Tiny encoder and RGB transforms."""

import mlx.core as mx
import mlx.nn as mn
import numpy as np

ml_header = """
#include <metal_tensor>
#include <MetalPerformancePrimitives/MetalPerformancePrimitives.h>
"""
proj_source = """
    using X = metal::dextents<int,2>;
    using S = metal::array<int,2>;
    using View = metal::tensor<device half, X, metal::tensor_inline>;
    const int t = int(threadgroup_position_in_grid.x);
    const int m0=(t/(N/TN))*TM;
    const int n0=(t%(N/TN))*TN;
    View left((device half*)(act+m0*K),X(K,TM), S{1,K});
    View right((device half*)(weights+n0*K),X(K,TN), S{1,K});
    View target(out + m0*N+n0,X(TN,TM),S{1,N});
    auto a=left.template slice<K,TM>(0,0);
    auto b=right.template slice<K,TN>(0,0);
    auto c=target.template slice<TN,TM>(0,0);
    constexpr auto desc = mpp::tensor_ops::matmul2d_descriptor(TM,TN,K,false,true,true);
    mpp::tensor_ops::matmul2d<desc, metal::execution_simdgroups<G>> op;
    // Keep accumulators in registers until the bias and optional epilogue.
    auto acc=op.template get_destination_cooperative_tensor<decltype(a),decltype(b),float>();
    op.run(a,b,acc);
    auto y=op.template get_destination_cooperative_tensor<decltype(a),decltype(b),half>();
    #pragma clang loop unroll(full)
    for (ushort j=0; j<acc.get_capacity(); j++) {
        auto rc = acc.get_multidimensional_index(j);
        float z=acc[j]+float(bias[n0+rc[0]]);
        if constexpr(FUSE==1) {
            y[j]=half(z)+table[(m0+rc[1])*N+n0+rc[0]];
        } else if constexpr(FUSE==2) {
            y[j]=table[as_type<ushort>(half(z))];
        } else {
            y[j]=half(z);
        }
    }
    y.store(c);
"""
# Generate all finite FP16 inputs once. The lookup reproduces GELU at
# the exact half-precision rounding point of the unfused projection.
domain = np.arange(65536, dtype=np.uint16).view(np.float16)
gelu_lut = mn.gelu(mx.array(domain))
mx.eval(gelu_lut)
del domain
linear_kernel = mx.fast.metal_kernel(
    name="projection_fused",
    input_names=["act", "weights", "bias", "table"],
    output_names=["out"],
    header=ml_header,
    source=proj_source,
)


def projection(x, weight, bias, tile, *, gelu=False, skip=None):
    """Tile a dense linear layer with bias and optional GELU or residual."""
    tm, tn, g = tile
    N, K = weight.shape
    M = x.size // K
    if (
        x.shape[-1] != K
        or bias.shape != (N,)
        or M % tm
        or N % tn
        or any(a.dtype != mx.float16 for a in (x, weight, bias))
    ):
        raise ValueError("The projection kernel requires aligned FP16 tiles")
    shape = (*x.shape[:-1], N)
    if skip is not None and (gelu or skip.shape != shape or skip.dtype != mx.float16):
        raise ValueError("Invalid residual for the projection")
    fuse = 2 if gelu else int(skip is not None)
    return linear_kernel(
        inputs=[x, weight, bias, gelu_lut if skip is None else skip],
        template=[("K", K), ("N", N), ("TM", tm), ("TN", tn), ("G", g), ("FUSE", fuse)],
        grid=(M // tm * (N // tn) * 32 * g, 1, 1),
        threadgroup=(32 * g, 1, 1),
        output_shapes=[shape],
        output_dtypes=[x.dtype],
    )[0]


pool_kernel = mx.fast.metal_kernel(
    name="pool_packed",
    input_names=["source"],
    output_names=["outp"],
    source="""
    const uint i = thread_position_in_grid.x;
    const uint hw=i/(CH/4),c=i%(CH/4);
    const uint idx=((hw/(W/2)*2*W)+(hw%(W/2))*2)*(CH/4)*P+c;
    const device half4* s = reinterpret_cast<const device half4*>(source);
    device half4* o = reinterpret_cast<device half4*>(outp);
    const uint d=(CH/4)*P;
    o[i]=max(max(s[idx],s[idx+d]),max(s[idx+W*d],s[idx+(W+1)*d]));
""",
)


def max_pool(x, P=1):
    """Pool only the first projection (Q for packed QKV) with a 2x2 stride."""
    n, h, w, c = x.shape
    if P not in (1, 3) or h % 2 or w % 2 or c % (4 * P) or x.dtype != mx.float16:
        raise ValueError("Unaligned max-pooling input")
    ch = c // P
    return pool_kernel(
        inputs=[x],
        template=[("W", w), ("CH", ch), ("P", P)],
        grid=(n * h * w * ch // 16, 1, 1),
        threadgroup=(256, 1, 1),
        output_shapes=[(n, h // 2, w // 2, ch)],
        output_dtypes=[mx.float16],
    )[0]


pool_attn_kernel = mx.fast.metal_kernel(
    name="pooled_4x16",
    input_names=["packed"],
    output_names=["result"],
    source="""
    // Each simdgroup owns one head of a 4x4 window of 96-D tokens.
    const uint idx = thread_position_in_grid.x;
    const uint lane = idx & 31u;
    const uint gh = idx >> 5;
    constexpr uint Q = 4;
    const uint head = gh % 4, window = gh / 4;
    const uint stride=3*4*96;
    const device half* p = packed + window * 16 * stride + head * 96 + 3*lane;
    float3 qs[Q];
    #pragma clang loop unroll(full)
    for (int j=0;j<Q;++j){
        uint q=j;
        uint token=(q/2)*8+(q%2)*2;
        float3 z;
        for(int d=0;d<3;++d){
            const device half* t = p+token*stride+d;
            z[d] = float(max(max(t[0],t[stride]),max(t[4*stride],t[5*stride])));
        }
        qs[j]=z*0.10206207261596575f; // 1 / sqrt(96)
    }
    float logits[Q];
    for(int j=0;j<Q;++j) logits[j]=-INFINITY;
    #pragma clang loop unroll(full)
    for(uint i=0;i<16;++i){
        const device half* kk=p+i*stride+384;
        float3 key = float3(kk[0],kk[1],kk[2]);
        for(int j=0;j<Q;++j){
            float s=simd_sum(fma(key.z,qs[j].z,fma(key.y,qs[j].y,key.x*qs[j].x)));
            logits[j]=lane==i?s:logits[j];
        }
    }
    // Lanes 0-15 carry the logits. The other lanes contribute zero.
    float denom[Q];
    for(int j=0;j<Q;++j){
        float ex=fast::exp(logits[j]-simd_max(logits[j]));
        denom[j]=simd_sum(ex);
        logits[j]=ex;
    }
    const device half* pv=packed+window*16*stride+head*96+lane+768;
    #pragma clang loop unroll(full)
    for(int d=0;d<3;++d){
        float4 sums[16];
        #pragma clang loop unroll(full)
        for (int i=0;i<16;++i) {
            float4 coeff;
            for(int j=0;j<4;++j) coeff[j]=simd_broadcast(logits[j],ushort(i));
            sums[i]=coeff*float(pv[i*stride+d*32]);
        }
        // Adjacent-pair FP32 tree matches the prior MLX reduction order.
        #pragma clang loop unroll(full)
        for(int k=1;k<16;k*=2) {
            #pragma clang loop unroll(full)
            for(int i=0;i<16;i+=2*k) sums[i]+=sums[i+k];
        }
        uint offset=window*4*384+head*96+lane+d*32;
        for(int j=0;j<4;++j) result[offset+j*384]=half(sums[0][j]/denom[j]);
    }
    """,
)


def pooled_attention(p):
    if p.shape != (1024, 4, 4, 1152) or p.dtype != mx.float16:
        raise ValueError("Expected 1024 windows with four 96-wide heads and packed QKV")
    return pool_attn_kernel(
        inputs=[p],
        grid=(1024 * 4 * 32, 1, 1),
        threadgroup=(128, 1, 1),
        output_shapes=[(1024, 2, 2, 384)],
        output_dtypes=[mx.float16],
    )[0]


pre_source = """
    uint p=thread_position_in_grid.x;
    uint u=p%1024, v=p/1024;
    float3 acc=0.0f;
    for(int j=0;j<4;j++){
        float kv=wy[4*v+j];
        if(kv==0.0f) continue;
        int row=yy[4*v+j];
        float3 t=0.0f;
        for(int i=0;i<4;i++){
            float ku=wx[4*u+i];
            if(ku==0.0f) continue;
            int base=3*(row+xx[4*u+i]);
            t+=float3(src[base],src[base+1],src[base+2])*(1.0f/255.0f)*ku;
        }
        acc+=kv*t;
    }
    half3 a=half3((acc-float3(0.485f,0.456f,0.406f))/float3(0.229f,0.224f,0.225f));
    res[3*p]=a.x;res[3*p+1]=a.y;res[3*p+2]=a.z;
"""
pre_kernel = mx.fast.metal_kernel(
    name="sample_rgb",
    input_names=["src", "xx", "wx", "yy", "wy"],
    output_names=["res"],
    source=pre_source,
)


def preprocess(rgb, weights):
    if rgb.shape not in ((720, 1280, 3), (1080, 1920, 3)) or rgb.dtype != np.uint8:
        raise ValueError("Expected one RGB uint8 frame from a 720p or 1080p sample.")
    h = rgb.shape[0]
    taps = [weights[f"{h}.{axis}.{part}"] for axis in ("x", "y") for part in ("index", "taps")]
    return pre_kernel(
        inputs=[mx.array(rgb), *taps],
        output_shapes=[(1, 1024, 1024, 3)],
        output_dtypes=[mx.float16],
        grid=(1024 * 1024, 1, 1),
        threadgroup=(256, 1, 1),
    )[0]


post_source = """
    uint i=thread_position_in_grid.x;
    float u=max(0.f,(float(i%W)+0.5f)*(256.f/float(W))-0.5f);
    float v=max(0.f,(float(i/W)+0.5f)*(256.f/float(H))-0.5f);
    int u0=int(u),v0=int(v),u1=min(u0+1,255),v1=min(v0+1,255);
    float a=mix(msk[256*v0+u0],msk[256*v0+u1],u-u0);
    float b=mix(msk[256*v1+u0],msk[256*v1+u1],u-u0);
    res[i]=mix(a,b,v-v0);
"""
post_kernel = mx.fast.metal_kernel(
    name="mask_resample",
    input_names=["msk"],
    output_names=["res"],
    source=post_source,
)


def postprocess(z, hw):
    h, w = hw
    out = post_kernel(
        inputs=[z],
        template=[("W", w), ("H", h)],
        output_shapes=[(h, w)],
        output_dtypes=[mx.float32],
        grid=(h * w, 1, 1),
        threadgroup=(256, 1, 1),
    )[0]
    native = mx.clip(z, -32.0, 32.0)
    return out, native
