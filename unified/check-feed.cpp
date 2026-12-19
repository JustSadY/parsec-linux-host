// Read a real publication from lowlat's two-seat test through the actual
// Sunshine IPC client. Exercise fragmented writes, refresh and malformed input.
#include "lowlat_video.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <thread>

int main(int argc, char **argv) {
    assert(argc == 2);
    std::ifstream file(argv[1], std::ios::binary);
    std::vector<uint8_t> packet(std::istreambuf_iterator<char>(file), {});
    assert(packet.size() > 20);
    int ends[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, ends) == 0);
    lowlat::feed stream(ends[0]);
    std::thread producer([&] {
        char command;
        assert(read(ends[1], &command, 1) == 1 && command == 'I');
        for (size_t pos = 0; pos < packet.size();) {
            auto n = write(ends[1], packet.data() + pos, std::min<size_t>(37, packet.size() - pos));
            assert(n > 0);
            pos += n;
        }
        auto invalid = packet;
        std::fill(invalid.begin()+4, invalid.begin()+8, 0xff);
        assert(write(ends[1], invalid.data(), 16) == 16);
        close(ends[1]);
    });
    assert(stream.refresh());
    lowlat::frame frame;
    assert(stream.receive(frame, [] { return false; }));
    assert(frame.idr && frame.width == 320 && frame.height == 240);
    assert(std::equal(frame.data.begin(), frame.data.end(), packet.begin()+16, packet.end()));
    std::cout.write(reinterpret_cast<char *>(frame.data.data()), frame.data.size());
    assert(!stream.receive(frame, [] { return false; }));
    producer.join();
}
