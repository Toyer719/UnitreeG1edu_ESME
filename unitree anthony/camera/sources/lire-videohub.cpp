#include <unitree/robot/channel/channel_factory.hpp>
#include <unitree/robot/go2/video/video_client.hpp>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <thread>

// Lecture seule : une seule API, GetImageSample, sans accès aux mouvements.
volatile std::sig_atomic_t stopped = 0;
void stop(int) { stopped = 1; }

int main(int argc, char** argv) {
  if (argc < 3 || argc > 4) {
    std::cerr << "Usage: lire-videohub interface sortie.jpg [--watch|--stream]\n";
    return 1;
  }
  const bool stream = argc == 4 && std::string(argv[3]) == "--stream";
  const bool watch = argc == 4 && (std::string(argv[3]) == "--watch" || stream);
  if (argc == 4 && !watch) return 1;
  std::signal(SIGINT, stop);
  std::signal(SIGTERM, stop);
  unitree::robot::ChannelFactory::Instance()->Init(0, argv[1]);
  unitree::robot::go2::VideoClient client;
  client.SetTimeout(3.0f);
  client.Init();
  std::this_thread::sleep_for(std::chrono::seconds(2));
  do {
    std::vector<uint8_t> image;
    const int code = client.GetImageSample(image);
    if (code || image.size() < 4 || image[0] != 0xff || image[1] != 0xd8) {
      std::cerr << "GetImageSample: code=" << code << ", octets=" << image.size() << '\n';
      if (!watch) return 2;
    } else {
      if (stream) {
        const uint32_t size = image.size();
        const unsigned char header[] = {static_cast<unsigned char>(size),
          static_cast<unsigned char>(size >> 8), static_cast<unsigned char>(size >> 16),
          static_cast<unsigned char>(size >> 24)};
        std::cout.write(reinterpret_cast<const char*>(header), 4);
        std::cout.write(reinterpret_cast<const char*>(image.data()), image.size());
        std::cout.flush();
        if (!std::cout) break;
      } else {
      const std::string temporary = std::string(argv[2]) + ".part";
      std::ofstream out(temporary, std::ios::binary);
      out.write(reinterpret_cast<const char*>(image.data()), image.size());
      out.close();
      if (!out || std::rename(temporary.c_str(), argv[2])) {
        std::cerr << "Impossible d’enregistrer l’image.\n";
        return 3;
      }
      if (!watch) std::cout << "GetImageSample: code=0, JPEG=" << image.size() << " octets, " << argv[2] << '\n';
      }
    }
    if (watch) std::this_thread::sleep_for(std::chrono::milliseconds(stream ? 90 : 1000));
  } while (watch && !stopped);
}
