// SPDX-License-Identifier: GPL-2.0-only
// Use a disposable work directory. All test fixtures are created below a new folder.
#include "core.hpp"
#include <iostream>
#include <iterator>
using namespace padselect;
int checks = 0;
void check(bool ok, const char* label) {
    if (!ok) throw std::runtime_error(label);
    std::cout << "OK " << ++checks << "  " << label << '\n';
}
template <typename F> void rejected(const char* label, F f) {
    try { f(); }
    catch (const Error&) { check(true,label); return; }
    throw std::runtime_error(label);
}

static std::string read_note(const Path& path) {
    std::ifstream f(path,std::ios::binary);
    if (!f) throw std::runtime_error("missing export metadata");
    return {std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>()};
}

static void test_candidates(const Path& work, const Bytes& stock, const Bytes& patched) {
    check(inspect_image(stock)==Kind::stock && inspect_image(patched)==Kind::modified,
          "known images retain strict identity");

    // Vary one character in unrelated menu text, keeping all guarded offsets fixed.
    Bytes update(stock), expected(patched);
    update[0x20075] ^= 0x20;
    expected[0x20075] ^= 0x20;
    check(inspect_image(update)==Kind::compatible, "unverified stock candidate");
    check(inspect_image(expected)==Kind::compatible_modified, "unverified patched candidate");
    const Bytes result = convert(update,Kind::compatible);
    check(result==expected && has_pc_profile(result), "only the v0.1.1 difference applied, text retained");
    check(convert(result,Kind::compatible_modified)==update, "unverified image round trip");
    rejected("strict apply refuses candidate",[&]{ convert(update,Kind::stock); });
    rejected("strict restore refuses candidate",[&]{ convert(result,Kind::modified); });
    rejected("trial apply refuses official identity",[&]{ convert(stock,Kind::compatible); });
    rejected("trial restore refuses known patch identity",[&]{ convert(patched,Kind::compatible_modified); });
    rejected("trial refuses double application",[&]{ convert(result,Kind::compatible); });
    rejected("trial refuses restore on original",[&]{ convert(update,Kind::compatible_modified); });

    Bytes partial(update);
    std::copy_n(result.begin()+0xB22A,4,partial.begin()+0xB22A);
    rejected("one patched call in otherwise original menu",[&]{ inspect_image(partial); });
    rejected("partial patch cannot be applied",[&]{ convert(partial,Kind::compatible); });
    rejected("partial patch cannot be reversed",[&]{ convert(partial,Kind::compatible_modified); });
    Bytes duplicate(result);
    std::copy_n(result.begin()+0x1F516,8,duplicate.begin()+0x20075);
    rejected("duplicate P2SLOT01 outside payload",[&]{ inspect_image(duplicate); });
    rejected("duplicate P2SLOT01 cannot be reversed",[&]{ convert(duplicate,Kind::compatible_modified); });
    for (const auto pos : {0x9B27,0xB296,0x1C6C7,0x1F900,0x125EC,0xFF06,0x2C4D5,0x3FF00}) {
        Bytes edited(update), editedPatch(result);
        edited[pos] ^= 1;
        editedPatch[pos] ^= 1;
        const auto suffix = " at offset " + std::to_string(pos);
        rejected(("unsupported change before apply" + suffix).c_str(),[&]{ inspect_image(edited); });
        rejected(("unsupported change after apply" + suffix).c_str(),[&]{ inspect_image(editedPatch); });
        rejected(("trial apply repeats full check" + suffix).c_str(),[&]{ convert(edited,Kind::compatible); });
        rejected(("trial restore repeats full check" + suffix).c_str(),[&]{ convert(editedPatch,Kind::compatible_modified); });
    }

    const Path input = work/"candidate"/"m3nu.bin", parent = work/"trial";
    fs::create_directory(input.parent_path());
    fs::create_directory(parent);
    write_new(input,update);
    const auto selected = sha(read(input));
    Bytes replacement(update);
    replacement[0x20076] ^= 0x20;
    check(inspect_image(replacement)==Kind::compatible, "replacement has the same candidate status");
    {
        std::ofstream f(input,std::ios::binary|std::ios::trunc);
        f.write(reinterpret_cast<const char*>(replacement.data()),replacement.size());
    }
    check(read(input)==replacement,"candidate file changed after selection");
    rejected("stale selection digest",[&]{ export_copy(input,parent,Kind::compatible,selected); });
    check(fs::is_empty(parent),"stale selection refused before reserving output");

    const Path original = Path("original")/"sd2snes"/"m3nu.bin";
    const Path edited = Path("patched")/"sd2snes"/"m3nu.bin";
    fs::remove(input);
    write_new(input,update);
    const auto out = export_copy(input,parent,Kind::compatible,selected);
    check(read(out/original)==update && read(out/edited)==result && read(input)==update,
          "trial export stores original and patched copies without changing input");
    const auto sums = read_note(out/"SHA256SUMS.txt");
    check(sums.find(selected+"  "+original.generic_string())!=std::string::npos &&
          sums.find(sha(result)+"  "+edited.generic_string())!=std::string::npos,
          "trial checksums refer to both actual files");
    check(!read_note(out/"REPORT.txt").empty(),"trial report");
    const auto restore = export_copy(out/edited,parent,Kind::compatible_modified,sha(result));
    check(restore!=out && read(restore/original)==update && !fs::exists(restore/"patched") &&
          read(out/edited)==result, "trial restore candidate only, input untouched");
    const auto reversed = read_note(restore/"SHA256SUMS.txt");
    check(reversed.find(selected+"  "+original.generic_string())!=std::string::npos &&
          reversed.find(edited.generic_string())==std::string::npos,"restore checksums match output");
    check(!read_note(restore/"REPORT.txt").empty(),"restore candidate report");
}

#ifdef _WIN32
int wmain(int argc, wchar_t** argv)
#else
int main(int argc, char** argv)
#endif
{
    try {
        if (argc!=3) throw std::runtime_error("usage: test_core <official m3nu.bin> <NEW temporary directory>");
        const Path file = argv[1], work = argv[2];
        if (!fs::create_directory(work)) throw std::runtime_error("test directory must be new");
        const Bytes stock = read(file);
        check(sha(stock) == ORIGINAL_SHA, "official SHA-256");
        auto patched = convert(stock,Kind::stock);
        check(sha(patched) == PATCHED_SHA && patched.size()==size,"output SHA-256 and length");
        check(convert(patched,Kind::modified) == stock,"byte-exact round trip");
        rejected("no double application",[&]{ convert(patched,Kind::stock); });
        rejected("no restore on stock",[&]{ convert(stock,Kind::modified); });
        rejected("unknown mode",[&]{ convert(stock,Kind::unknown); });
        rejected("v0.1.0 input",[]{ inspect(PREVIOUS_SHA); });
        rejected("v0.2.0-rc1 input",[]{ inspect(RC1_SHA); });
        check(inspect(sha(stock)) == Kind::stock && inspect(sha(patched)) == Kind::modified,"stock and v0.1.1");
        check(!has_pc_profile(stock) && has_pc_profile(patched),"P2SLOT01 and JSL");
        auto torn = patched;
        torn[0xb22b] ^= 1;
        check(!has_pc_profile(torn),"wrong JSL");
        torn = patched;
        torn[0x1f525] ^= 1;
        check(!has_pc_profile(torn),"wrong slot order");
        rejected("torn slot profile",[&]{convert(torn,Kind::modified);});
        auto altered = stock;
        altered.back() ^= 1;
        rejected("one-byte change",[&]{ convert(altered,Kind::stock); });
        rejected("truncated input",[&]{ convert(Bytes(size-1),Kind::stock); });
        rejected("oversized input",[&]{ convert(Bytes(size+1),Kind::stock); });
        rejected("invalid hex digit",[]{ nibble('x'); });
        const auto menu = work / "menu.bin";
        fs::copy_file(file,menu);
        rejected("identical bytes, wrong filename",[&]{ read(menu); });
        Path old = work / "Plus31-PadSelect-patched-0001";
        fs::create_directory(old); fs::copy_file(file,old / "m3nu.bin");
        fs::create_directory(work / "INCOMPLETE-Plus31-PadSelect-patched-0002");
        rejected("exclusive file creation",[&]{write_new(old / "m3nu.bin",patched);});
        check(read(old / "m3nu.bin") == stock,"existing output preserved");
        auto folder = work / fs::u8path(u8"検証用 フォルダー");
        fs::create_directory(folder);
        fs::copy_file(file,folder / "m3nu.bin");
        const auto src = folder / "m3nu.bin";
        auto out = export_copy(src,work,Kind::stock,sha(stock));
        check(out.filename()=="Plus31-PadSelect-patched-0003","directory collisions skipped");
        const Path original = Path("original")/"sd2snes"/"m3nu.bin";
        const Path edited = Path("patched")/"sd2snes"/"m3nu.bin";
        check(read(out / original)==stock && read(out / edited)==patched,"both output files");
        check(read(src)==stock && read(file)==stock,"Unicode source unchanged");
        check(export_copy(src,work,Kind::stock,sha(stock))!=out,"repeated export gets a fresh directory");
        auto restore = export_copy(out / edited,work,Kind::modified,sha(patched));
        check(read(restore / original)==stock && !fs::exists(restore / "patched"),"restore writes original only");
        check(read(out / edited)==patched,"restore leaves input untouched");
        rejected("source replaced between check and export",[&]{export_copy(out/edited,work,Kind::stock,sha(stock));});
        fs::resize_file(src,size-1);
        rejected("truncated file on disk",[&]{ read(src); });
        fs::resize_file(src,size+1);
        rejected("oversized file on disk",[&]{ read(src); });
        check(read(file)==stock, "original still intact");
        test_candidates(work,stock,patched);
        std::cout << "PASS " << checks << " checks; fixtures retained in the new directory.\n";
    }
    catch (const Error& e) { std::cerr << e.message << '\n'; return 1; }
    catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
    return 0;
}
