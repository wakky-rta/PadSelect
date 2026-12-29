// SPDX-License-Identifier: GPL-2.0-only
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <bcrypt.h>
#else
// Linux test driver only. The Windows application uses the OS hash provider.
#include <openssl/sha.h>
#include <unistd.h>
#include <fcntl.h>
#endif
#ifndef DATA_HEADER
#define DATA_HEADER "patch_data.h"
#endif
#include DATA_HEADER
#include "compat_data.h"

namespace padselect {
namespace fs = std::filesystem;
using Path = fs::path;
using Bytes = std::vector<unsigned char>;
constexpr size_t size = 524288;
enum class Kind { unknown, stock, modified, compatible, compatible_modified };
struct Error { std::string message; };
inline void ensure(bool ok, const char* message) {
    if (!ok) throw Error{message};
}

inline std::string sha(const Bytes& b) {
    unsigned char hash[32]{};
#ifdef _WIN32
    BCRYPT_ALG_HANDLE provider = nullptr;
    BCRYPT_HASH_HANDLE h = nullptr;
    auto rc = BCryptOpenAlgorithmProvider(&provider, BCRYPT_SHA256_ALGORITHM, nullptr, 0);
    if (rc >= 0) rc = BCryptCreateHash(provider, &h, nullptr, 0, nullptr, 0, 0);
    if (rc >= 0) rc = BCryptHashData(h, const_cast<PUCHAR>(b.data()), ULONG(b.size()), 0);
    if (rc >= 0) rc = BCryptFinishHash(h, hash, sizeof(hash), 0);
    if (h) BCryptDestroyHash(h);
    if (provider) BCryptCloseAlgorithmProvider(provider, 0);
    ensure(rc >= 0, "Windows の SHA-256 計算に失敗しました。");
#else
    ensure(SHA256(b.data(), b.size(), hash) != nullptr, "SHA-256 計算に失敗しました。");
#endif
    std::string text;
    for (auto c : hash) {
        const char* hex = "0123456789abcdef";
        text += hex[c >> 4]; text += hex[c & 15];
    }
    return text;
}

inline Kind identify(const std::string& digest) {
    if (digest == ORIGINAL_SHA) return Kind::stock;
    if (digest == PATCHED_SHA) return Kind::modified;
    return Kind::unknown;
}

constexpr const char PREVIOUS_SHA[] = "5b3e4590708757cef79996ab754bfac9a8d3a084e6c80175b3ba5ebb07a268ee";
constexpr const char RC1_SHA[] = "e524791838ffffd0eb64c26a976ee8f007ca094a6a27ca7d3e3bc2f46652435f";
inline Kind inspect(const std::string& hash) {
    ensure(hash != PREVIOUS_SHA, "v0.1.0 適用済みです。重ねて適用せず、公式 v3.1 の原本を選んでください。");
    ensure(hash != RC1_SHA, "v0.2.0-rc1 です。公式 v3.1 一式の環境で原本を使ってください。");
    return identify(hash);
}

inline bool has_pc_profile(const Bytes& image) {
    const unsigned char call[] = {0x22,0x26,0xf5,0xc1};
    const unsigned char table[] = {'P','2','S','L','O','T','0','1',0x00,0x28,0x00,0x21,0x00,0x24,0x00,0x22};
    return image.size() == size &&
        std::equal(call, call+sizeof(call), image.data()+0xb22a) &&
        std::equal(table, table+sizeof(table), image.data()+0x1f516);
}

inline unsigned nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    throw Error{"差分データの形式が不正です。"};
}

inline bool trial(Kind k) {
    return k == Kind::compatible || k == Kind::compatible_modified;
}
inline bool unpatched(Kind k) {
    return k == Kind::stock || k == Kind::compatible;
}
inline Kind opposite(Kind k) {
    if (k == Kind::stock) return Kind::modified;
    if (k == Kind::modified) return Kind::stock;
    if (k == Kind::compatible) return Kind::compatible_modified;
    if (k == Kind::compatible_modified) return Kind::compatible;
    throw Error{"対象外のデータです。"};
}

// The SNES complement pair is a format check, not a proof of integrity.
// Reject even a possible reuse of the reserved long addresses elsewhere.
inline void check_layout(const Bytes& image, bool edited) {
    ensure((image[0xffdc] ^ image[0xffde]) == 255 &&
           (image[0xffdd] ^ image[0xffdf]) == 255, "ヘッダーのチェックサムと補数が対応しません。");
    constexpr char mark[] = "P2SLOT01";
    for (size_t i = 0; i+2 < image.size(); ++i) {
        if (image[i] == 'P' && i+8 <= image.size() &&
            std::equal(mark, mark+8, image.begin()+i))
            ensure(edited && i == 0x1f516, "別の位置に P2SLOT01 が見つかりました。");
        if (edited && (i == 0xa431 || i == 0xb22b || i == 0xb3a1 ||
                      (i >= 0x1f500 && i+3 <= 0x1f6d8))) continue;
        if (image[i+2] == 0xc1 && (image[i+1] == 0xf5 ||
            (image[i+1] == 0xf6 && image[i] < 0xd8)))
            throw Error{"追加コードの配置先と競合する可能性がある参照を検出しました。"};
        if (image[i+2] == 0xff && ((image[i] == 0xb8 && image[i+1] == 1) ||
            (image[i] == 0x3f && image[i+1] == 2)))
            throw Error{"実行時の予約領域と競合する可能性がある参照を検出しました。"};
    }
}

inline Kind inspect_image(const Bytes& image) {
    ensure(image.size() == size, "対象サイズは 524,288 バイトです。");
    const auto known = inspect(sha(image));
    if (known != Kind::unknown) return known;
    // Each changed window must be entirely original or entirely patched.
    // Mixing states is forbidden. All other guarded windows must match too.
    bool clean = true, edited = true;
    for (const auto& region : GUARDS) {
        ensure(region.begin < region.end && region.end <= size, "照合データの範囲が不正です。");
        const auto digest = sha(Bytes(image.begin()+region.begin, image.begin()+region.end));
        clean = clean && digest == region.stock;
        edited = edited && digest == region.patched;
        if (!clean && !edited) {
            char pos[40];
            std::snprintf(pos, sizeof pos, " (0x%05X-0x%05X)", region.begin, region.end-1);
            throw Error{std::string("対象外または一部適用済み。照合失敗　") + region.name + pos};
        }
    }
    ensure(clean != edited, "パッチの状態を判定できません。");
    check_layout(image, edited);
    return edited ? Kind::compatible_modified : Kind::compatible;
}

inline Bytes convert(const Bytes& in, Kind from) {
    ensure(from != Kind::unknown && inspect_image(in) == from,
           "選択したファイルの内容が変わったか、対象外のバージョンです。");
    const bool apply = unpatched(from);
    Bytes out(in);
    std::vector<bool> used(size);
    for (const auto& delta : CHANGES) {
        const std::string a = apply ? delta.before : delta.after;
        const std::string b = apply ? delta.after : delta.before;
        ensure(!a.empty() && a.size() == b.size() && a.size() % 2 == 0 &&
               delta.offset < size && a.size() / 2 <= size - delta.offset,
               "差分の範囲またはサイズに誤りがあります。");
        for (size_t i = 0; i < a.size(); i += 2) {
            const auto j = delta.offset + i / 2;
            ensure(!used[j] && in[j] == (nibble(a[i]) << 4 | nibble(a[i+1])),
                   "差分が重複しているか、変更前のバイトが一致しません。");
            used[j] = true;
            out[j] = static_cast<unsigned char>(nibble(b[i]) << 4 | nibble(b[i+1]));
        }
    }
    ensure(inspect_image(out) == opposite(from), "変換後の SHA-256 または対象処理が一致しません。");
    for (size_t i=0; i<size; ++i)
        ensure(used[i] || in[i]==out[i], "対象範囲外に変更が見つかりました。");
    ensure(has_pc_profile(apply ? out : in), "PC 連携用の呼び出し先または番号表が不正です。");
    return out;
}

inline Bytes read(const Path& path) {
    std::string leaf = path.filename().u8string();
    for (auto& c : leaf) if (c >= 'A' && c <= 'Z') c = char(c + 32);
    ensure(leaf == "m3nu.bin", "Mk.III 用の m3nu.bin を選択してください。");
    ensure(fs::is_regular_file(fs::symlink_status(path)), "通常のファイルを選択してください。");
    Bytes data(size);
#ifdef _WIN32
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
                           OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    ensure(h != INVALID_HANDLE_VALUE, "ファイルを開けません。アクセス権を確認してください。");
    BY_HANDLE_FILE_INFORMATION info{};
    bool regular = GetFileInformationByHandle(h, &info) && GetFileType(h) == FILE_TYPE_DISK &&
                   !(info.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY));
    bool exact = regular && !info.nFileSizeHigh && info.nFileSizeLow == size;
    DWORD n = 0;
    bool ok = exact && ReadFile(h, data.data(), DWORD(size), &n, nullptr) && n == size;
    CloseHandle(h);
    ensure(regular, "リンクを含まない通常ファイルを指定してください。");
    ensure(exact, "対象サイズは 524,288 バイトです。");
    ensure(ok, "ファイルを最後まで読み込めませんでした。");
#else
    std::ifstream f(path, std::ios::binary);
    f.read(reinterpret_cast<char*>(data.data()), size);
    ensure(static_cast<size_t>(f.gcount()) == size && f.peek() == EOF, "対象サイズは 524,288 バイトです。");
#endif
    return data;
}

inline void write_new(const Path& path, const Bytes& data) {
#ifdef _WIN32
    HANDLE h = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                           FILE_ATTRIBUTE_NORMAL, nullptr);
    ensure(h != INVALID_HANDLE_VALUE, "ファイルを新規作成できません。既存ファイルは保護されます。");
    DWORD n = 0;
    bool ok = WriteFile(h, data.data(), DWORD(data.size()), &n, nullptr)
              && n == data.size() && FlushFileBuffers(h);
    ok = CloseHandle(h) && ok;
#else
    auto f = std::fopen(path.c_str(), "wbx");
    ensure(f != nullptr, "新しいファイルを作成できません。");
    bool ok = std::fwrite(data.data(), 1, data.size(), f) == data.size() &&
              std::fflush(f) == 0 && fsync(fileno(f)) == 0;
    ok = std::fclose(f) == 0 && ok;
#endif
    ensure(ok, "書き込みに失敗しました。空き容量を確認してください。");
    Bytes verify;
    if (path.filename() == "m3nu.bin") {
        verify = read(path);
    } else {
        ensure(fs::is_regular_file(fs::symlink_status(path)), "記録を確認できません。");
        std::ifstream f(path, std::ios::binary);
        verify.resize(data.size());
        f.read(reinterpret_cast<char*>(verify.data()), static_cast<std::streamsize>(verify.size()));
        ensure(f.good() && f.peek() == EOF && !f.bad(), "記録を最後まで読み込めません。");
    }
    ensure(verify == data && sha(verify) == sha(data), "書き込み後の照合に失敗しました。");
}

inline Path export_copy(const Path& source, const Path& parent, Kind expected,
                        const std::string& selected_sha) {
    const auto input = read(source);
    ensure(sha(input) == selected_sha, "選択後に内容が変わりました。ファイルを選び直してください。");
    const auto output = convert(input, expected);
    const bool apply = unpatched(expected);
    ensure(convert(output, opposite(expected)) == input,
           "逆変換の結果が元ファイルと一致しません。");
    ensure(fs::is_directory(parent), "PC 上の保存先フォルダーを選んでください。");
    // Reserve a new directory exclusively. Only a fully checked tree is renamed.
    // Do not remove or replace any file on failure, including pre-existing paths.
    Path pending, dest;
    bool reserved = false;
    for (unsigned i = 1; i <= 9999; ++i) {
        char suffix[80];
        std::snprintf(suffix, sizeof suffix, "Plus31-PadSelect-%s-%04u",
                      trial(expected) ? (apply ? "TRIAL-patched" : "TRIAL-restored")
                                      : (apply ? "patched" : "restored"), i);
        dest = parent / suffix;
        pending = parent / (std::string("INCOMPLETE-") + suffix);
        if (fs::exists(dest) || fs::exists(pending)) continue;
        if (fs::create_directory(pending)) { reserved = true; break; }
        pending.clear();
    }
    ensure(reserved && fs::is_directory(pending) && !fs::exists(dest),
           "出力先に新しいフォルダーを作成できません。");
    auto write_side = [&](const char* side, const Bytes& bytes) {
        Path dir = pending / side;
        ensure(fs::create_directory(dir) && fs::create_directory(dir / "sd2snes"),
               "保存用フォルダーを作成できません。");
        write_new(dir / "sd2snes" / "m3nu.bin", bytes);
    };
    write_side("original", apply ? input : output);
    if (apply) write_side("patched", output);
    const auto pre = sha(apply ? input : output);
    const auto post = sha(apply ? output : input);
    std::string sums = pre + "  original/sd2snes/m3nu.bin\n";
    if (apply) sums += post + "  patched/sd2snes/m3nu.bin\n";
    write_new(pending / "SHA256SUMS.txt", Bytes(sums.begin(), sums.end()));
    std::string report = "\xef\xbb\xbfPadSelect v0.1.2 / patch v0.1.1 / P2SLOT01\r\n";
    report += trial(expected)
        ? "TRIAL / 未確認版。固定位置の34範囲が一致。破損や他モジュールとの互換性は未確認です。\r\n"
        : "KNOWN / 公式 v3.1 と適用後のファイル全体の SHA-256 を照合済み。\r\n";
    report += apply ? "APPLY / original は入力の控えです。\r\n" :
                      "RESTORE / original はパッチ部分を元に戻した結果です。\r\n";
    report += "Original SHA-256  " + pre + "\r\nPatched SHA-256   " + post +
              "\r\nP2SLOT01 / 6 edits / round trip OK\r\n";
    write_new(pending / "REPORT.txt", Bytes(report.begin(), report.end()));
    ensure(read(source) == input, "処理中に入力ファイルが変更されました。");
#ifdef _WIN32
    bool renamed = MoveFileExW(pending.c_str(), dest.c_str(), MOVEFILE_WRITE_THROUGH);
#else
    bool renamed = renameat2(AT_FDCWD, pending.c_str(), AT_FDCWD, dest.c_str(), RENAME_NOREPLACE) == 0;
#endif
    ensure(renamed, "最終フォルダーを確定できません。保存先を変更してください。");
    return dest;
}
} // namespace padselect
