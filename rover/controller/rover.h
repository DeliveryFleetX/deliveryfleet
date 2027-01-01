// Talks to the rover server on this Mac. Used by connect.cpp and gamepad.cpp.
#pragma once

#include <curl/curl.h>

#include <algorithm>
#include <fstream>
#include <string>

const std::string SERVER_DIR = "my-earth-rovers";
#ifndef ROVER_SERVER
#define ROVER_SERVER "http://127.0.0.1:8000"
#endif

struct Reply {
    long status = 0;  // 0 means that nothing answered
    std::string body;
};

inline size_t save(char* data, size_t size, size_t count, void* body) {
    static_cast<std::string*>(body)->append(data, size * count);
    return size * count;
}

// Sends a POST when there is a JSON body, otherwise a GET.
inline Reply request(const std::string& path, const std::string& key, const std::string& json = "",
                     long timeout_ms = 30000) {
    Reply reply;
    CURL* curl = curl_easy_init();
    curl_slist* headers = curl_slist_append(nullptr, ("Authorization: Bearer " + key).c_str());
    headers = curl_slist_append(headers, "Content-Type: application/json");
    curl_easy_setopt(curl, CURLOPT_URL, (ROVER_SERVER + path).c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
    curl_easy_setopt(curl, CURLOPT_PROXY, "");  // local server: no proxy
    curl_easy_setopt(curl, CURLOPT_NOSIGNAL, 1L);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT_MS, timeout_ms);
    if (!json.empty()) curl_easy_setopt(curl, CURLOPT_POSTFIELDS, json.c_str());
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, save);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &reply.body);
    if (curl_easy_perform(curl) == CURLE_OK) curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &reply.status);
    curl_slist_free_all(headers);
    curl_easy_cleanup(curl);
    return reply;
}

// ROVER_API_KEY from the server's .env file, or "" when it is missing.
inline std::string read_key() {
    const std::string name = "ROVER_API_KEY=";
    std::ifstream file(SERVER_DIR + "/.env");
    for (std::string line; std::getline(file, line);) {
        if (line.rfind(name, 0) != 0) continue;
        std::string key = line.substr(name.size());
        while (!key.empty() && std::string("\"' \r").find(key.back()) != std::string::npos) key.pop_back();
        return key.substr(std::min(key.find_first_not_of("\"' "), key.size()));
    }
    return "";
}
