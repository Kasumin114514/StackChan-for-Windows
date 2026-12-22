#pragma once

#include <iostream>
#include <vector>
#include <fcntl.h>
#include <io.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Storage.Streams.h>
#include <winrt/Windows.Media.SpeechSynthesis.h>

// tools/speech.py sends one UTF-8 message on stdin and reads WAV bytes from stdout.
// The Japanese voice comes from Windows. No voice model ships in this worker.
inline int runSpeechWorker() {
    using winrt::Windows::Media::SpeechSynthesis::SpeechSynthesizer;
    using winrt::Windows::Storage::Streams::DataReader;
    constexpr size_t maxText = 16384;
    constexpr size_t maxWav = 4 * 1024 * 1024;
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    std::string text(maxText + 1, '\0');
    std::cin.read(text.data(), text.size());
    text.resize(static_cast<size_t>(std::cin.gcount()));
    if (text.empty() || text.size() > maxText) return 3;
    try {
        winrt::init_apartment();
        SpeechSynthesizer synthesizer;
        bool japanese = false;
        for (const auto& voice : SpeechSynthesizer::AllVoices()) {
            const auto language = voice.Language();
            if (language == L"ja" || std::wstring_view(language).substr(0, 3) == L"ja-") {
                synthesizer.Voice(voice);
                japanese = true;
                break;
            }
        }
        if (!japanese) return 2;
        const auto speech = synthesizer.SynthesizeTextToStreamAsync(winrt::to_hstring(text)).get();
        const auto size = speech.Size();
        if (size == 0 || size > maxWav) return 3;
        DataReader reader(speech.GetInputStreamAt(0));
        if (reader.LoadAsync(static_cast<uint32_t>(size)).get() != size) return 1;
        std::vector<uint8_t> audio(static_cast<size_t>(size));
        reader.ReadBytes(audio);
        std::cout.write(reinterpret_cast<const char*>(audio.data()), audio.size());
        return std::cout ? 0 : 1;
    } catch (const winrt::hresult_error& error) {
        std::cerr << winrt::to_string(error.message()) << '\n';
        return 1;
    }
}
