// Windows helper for StackChan camera preview, face tracking and voice synthesis.
#define NOMINMAX
#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/objdetect.hpp>
#include "stackchan_speech.hpp"

static int runFaceWorker(const std::filesystem::path& model, bool sensitivityPerFrame) {
    struct Sensitivity {
        int minNeighbors;
        int minFaceSize;
    };
    // Level 3 keeps the original detection settings.
    constexpr Sensitivity levels[] = {{7, 46}, {6, 40}, {5, 34}, {4, 30}, {3, 26}};
    // The bundled OpenCV cascade carries its own Intel license in the XML header.
    std::ifstream modelFile(model, std::ios::binary);
    if (!modelFile) throw std::runtime_error("Face model file not found.");
    const std::string xml((std::istreambuf_iterator<char>(modelFile)), {});
    cv::FileStorage storage(xml, cv::FileStorage::READ | cv::FileStorage::MEMORY);
    cv::CascadeClassifier detector;
    if (!storage.isOpened() || !detector.read(storage.getFirstTopLevelNode()))
        throw std::runtime_error("Cannot load face model.");
    cv::setNumThreads(1);
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    const auto headerBytes = sizeof(uint32_t) * (sensitivityPerFrame ? 6 : 5);
    std::cout << "ready\n" << std::flush;
    for (;;) {
        // Little-endian JPEG size, camera dimensions, preview dimensions, and optional sensitivity.
        uint32_t header[6];
        std::cin.read(reinterpret_cast<char*>(header), headerBytes);
        if (std::cin.eof() && std::cin.gcount() == 0) return 0;
        if (!std::cin || header[0] < 4 || header[0] > 256 * 1024 ||
            header[1] == 0 || header[2] == 0 || header[1] > 640 || header[2] > 480 ||
            header[3] == 0 || header[4] == 0 || header[3] > 1280 || header[4] > 960)
            throw std::runtime_error("Invalid face frame header.");
        const uint32_t sensitivity = sensitivityPerFrame ? header[5] : 3;
        if (sensitivity < 1 || sensitivity > sizeof(levels) / sizeof(levels[0]))
            throw std::runtime_error("Invalid face detection sensitivity.");
        const auto level = levels[sensitivity - 1];
        std::vector<unsigned char> jpeg(header[0]);
        if (!std::cin.read(reinterpret_cast<char*>(jpeg.data()), jpeg.size()))
            throw std::runtime_error("Incomplete face frame.");
        const cv::Mat frame = cv::imdecode(jpeg, cv::IMREAD_COLOR | cv::IMREAD_IGNORE_ORIENTATION);
        if (frame.empty() || frame.cols != static_cast<int>(header[1]) || frame.rows != static_cast<int>(header[2]))
            throw std::runtime_error("Invalid JPEG in face frame.");
        cv::Mat gray;
        cv::cvtColor(frame, gray, cv::COLOR_BGR2GRAY);
        cv::equalizeHist(gray, gray);
        std::vector<cv::Rect> faces;
        detector.detectMultiScale(gray, faces, 1.12, level.minNeighbors, 0,
                                  cv::Size(level.minFaceSize, level.minFaceSize));
        std::stable_sort(faces.begin(), faces.end(), [](const cv::Rect& a, const cv::Rect& b) {
            return a.area() > b.area();
        });
        if (faces.size() > 64) faces.resize(64);

        const double scale = std::min({static_cast<double>(header[3]) / frame.cols,
                                      static_cast<double>(header[4]) / frame.rows, 2.0});
        const cv::Size dimensions(std::max(1, static_cast<int>(frame.cols * scale)),
                                  std::max(1, static_cast<int>(frame.rows * scale)));
        cv::Mat preview;
        if (dimensions == frame.size()) preview = frame;
        else cv::resize(frame, preview, dimensions, 0, 0, scale > 1 ? cv::INTER_LINEAR : cv::INTER_AREA);
        std::vector<unsigned char> png;
        if (!cv::imencode(".png", preview, png, {cv::IMWRITE_PNG_COMPRESSION, 1}))
            throw std::runtime_error("Cannot encode the camera preview.");
        std::cout << png.size() << ' ' << faces.size();
        for (const auto& face : faces)
            std::cout << ' ' << face.x << ' ' << face.y << ' ' << face.width << ' ' << face.height;
        std::cout << '\n';
        std::cout.write(reinterpret_cast<const char*>(png.data()), png.size());
        std::cout.flush();
    }
}

int wmain(int argc, wchar_t** argv) {
    try {
        if (argc == 3 && std::wstring_view(argv[1]) == L"--face-worker-live") return runFaceWorker(argv[2], true);
        if (argc == 3 && std::wstring_view(argv[1]) == L"--face-worker") return runFaceWorker(argv[2], false);
        if (argc == 2 && std::wstring_view(argv[1]) == L"--speech-worker") return runSpeechWorker();
        std::cerr << "StackChanWorker: --face-worker-live MODEL or --speech-worker\n";
        return argc == 2 && std::wstring_view(argv[1]) == L"--help" ? 0 : 2;
    } catch (const std::exception& error) {
        std::cerr << "StackChan worker: " << error.what() << '\n';
        return 1;
    }
}
