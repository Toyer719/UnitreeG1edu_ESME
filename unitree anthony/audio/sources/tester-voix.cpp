#include <algorithm>
#include <chrono>
#include <csignal>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <thread>
#include <vector>
#include <unitree/robot/channel/channel_factory.hpp>
#include <unitree/robot/g1/audio/g1_audio_client.hpp>

volatile std::sig_atomic_t interrupted = 0;
void interrupt(int) { interrupted = 1; }

// API audio seulement : aucun client de locomotion, geste ou éclairage.
int main(int argc, char** argv) {
  int requested_volume = -1;
  if (argc == 4 && std::string(argv[3]) != "habituel") {
    const std::string value = argv[3];
    if (!value.empty() && value.size() <= 3 &&
        value.find_first_not_of("0123456789") == std::string::npos) {
      requested_volume = std::stoi(value);
    }
    if (requested_volume < 1 || requested_volume > 100) {
      std::cerr << "Volume attendu : habituel ou entier entre 1 et 100.\n";
      return 1;
    }
  }
  if (argc != 3 && argc != 4) {
    std::cerr << "Usage: tester-voix interface fichier.pcm ou --natif [habituel|volume]\n";
    return 1;
  }
  const bool native = std::string(argv[2]) == "--natif";
  std::vector<uint8_t> pcm;
  if (!native) {
    std::ifstream input(argv[2], std::ios::binary);
    if (!input) return 1;
    pcm.assign(std::istreambuf_iterator<char>(input), {});
  }
  if (!native && (pcm.empty() || pcm.size() % 2 || pcm.size() > 32000 * 90)) {
    std::cerr << "Échantillon invalide ou supérieur à 90 secondes.\n";
    return 1;
  }
  std::signal(SIGINT, interrupt);
  std::signal(SIGTERM, interrupt);
  unitree::robot::ChannelFactory::Instance()->Init(0, argv[1]);
  unitree::robot::g1::AudioClient audio;
  audio.Init();
  audio.SetTimeout(3.0f);
  std::this_thread::sleep_for(std::chrono::seconds(1));
  uint8_t original = 0;
  int code = audio.GetVolume(original);
  if (code) {
    std::cerr << "Lecture du volume impossible : " << code << '\n';
    return 2;
  }
  std::cout << "Volume initial : " << unsigned(original) << "%\n";
  const uint8_t test_volume = requested_volume >= 0 ? requested_volume :
      (argc == 4 ? original : (native ? 40 : 30));
  std::cout << "Volume de test : " << unsigned(test_volume) << "%\n";
  code = audio.SetVolume(test_volume);
  if (code) {
    std::cerr << "Réglage temporaire impossible : " << code << '\n';
    audio.SetVolume(original);
    return 2;
  }
  int result = 0;
  const std::string app = "esme-dialogue";
  const std::string stream = std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
  try {
    if (native) {
      code = audio.TtsMaker("Hello. This is a voice test.", 1);
      std::cout << "TTS natif anglais : code=" << code << std::endl;
      if (code) throw std::runtime_error("TtsMaker : code=" + std::to_string(code));
      std::this_thread::sleep_for(std::chrono::seconds(6));
    } else {
    for (size_t offset = 0; offset < pcm.size() && !interrupted; offset += 32000) {
      const size_t end = std::min(offset + 32000, pcm.size());
      code = audio.PlayStream(app, stream, {pcm.begin() + offset, pcm.begin() + end});
      if (code) throw std::runtime_error("PlayStream : code=" + std::to_string(code));
      const auto duration = std::chrono::milliseconds((end - offset) * 1000 / 32000);
      std::this_thread::sleep_for(duration);
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(400));
    std::cout << "Échantillon envoyé au service audio du G1.\n";
    }
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    result = 2;
  }
  audio.PlayStop(app);
  const int restore = audio.SetVolume(original);
  std::cout << "Restauration du volume à " << unsigned(original) << "% : code=" << restore << '\n';
  return result ? result : (restore ? 2 : (interrupted ? 130 : 0));
}
