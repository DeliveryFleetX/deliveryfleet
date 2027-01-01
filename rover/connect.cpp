// Connects to the rover and opens its local dashboard. It never sends a drive command.
//
// Build:  clang++ -std=c++17 connect.cpp -lcurl -o connect
// Run:    ./connect        (from this folder)

#include <sys/wait.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <string>

#include "rover.h"

const int WAIT_SECONDS = 60;

pid_t start_server() {
    pid_t pid = fork();
    if (pid == 0) {
        if (chdir(SERVER_DIR.c_str()) == 0)
            execl(".venv/bin/hypercorn", "hypercorn", "main:app", "--bind", "127.0.0.1:8000", nullptr);
        perror("Cannot start the rover server");
        _exit(1);
    }
    return pid;
}

int main() {
    const std::string key = read_key();
    if (key.empty()) {
        std::cerr << "No ROVER_API_KEY in " << SERVER_DIR << "/.env. Run this from the rover folder.\n";
        return 1;
    }

    pid_t server = 0;  // stays 0 when the server was already running
    if (request("/status", key).status == 0) {
        std::cout << "Starting the rover server" << std::endl;
        server = start_server();
        if (server < 0) {
            perror("Cannot start the rover server");
            return 1;
        }
    }

    // The first /data request makes the server connect to the rover. It answers {} until the rover reports.
    std::cout << "Connecting to the rover" << std::endl;
    bool connected = false;
    for (int second = 0; second < WAIT_SECONDS && !connected; ++second) {
        if (server > 0 && waitpid(server, nullptr, WNOHANG) == server) {
            std::cerr << "The rover server stopped. Its message is above.\n";
            return 1;
        }
        Reply data = request("/data", key);
        if (data.status == 401) {
            std::cerr << "The running server uses a different ROVER_API_KEY.\n";
            return 1;
        }
        connected = data.status == 200 && data.body.find("\"battery\"") != std::string::npos;
        if (!connected) sleep(1);
    }
    std::cout << (connected ? "Rover connected" : "No report from the rover yet. The dashboard may say why")
              << std::endl;

    std::system("open http://localhost:8000");
    std::cout << "Dashboard opened. If it asks for a key, use ROVER_API_KEY from " << SERVER_DIR << "/.env"
              << std::endl;

    if (server > 0) {
        std::cout << "Press Ctrl+C to stop the server" << std::endl;
        waitpid(server, nullptr, 0);
    }
    return connected ? 0 : 1;
}
