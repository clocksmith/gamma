#!/usr/bin/env python3
"""Apply a compiler include fix and log incumbents in the archived solver."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

SOURCE_SHA256 = "0c72963ca7147ee0aec2fe48b8141cc11af930983c65c9f5d909468629a98b10"
SOURCES = ("StringFactorization", "SubstringStore", "SCSolver", "ProblemInstance", "Solution",
           "BranchAndBoundNode", "BranchAndBoundSolver", "Multipliers", "SimpleBoundProvider",
           "IntervalNumbering", "LagrangianBoundProvider")

INCUMBENT = """
            cout << "INCUMBENT_BEGIN " << best_solution->getScore() << '\\n';
            const auto& chosen = best_solution->getSubstrings();
            for (size_t i = chosen.find_first(); i != boost::dynamic_bitset<>::npos; i = chosen.find_next(i)) {
                cout << "ENTRY ";
                for (unsigned char c : instance.getSubstrings().getSubstring(i)) {
                    const char* hex = "0123456789abcdef";
                    cout << hex[c >> 4] << hex[c & 15];
                }
                cout << '\\n';
            }
            cout << "INCUMBENT_END" << endl;
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise SystemExit("Canzar archive does not match the pinned SHA-256")
    args.destination.mkdir()
    with ZipFile(args.archive) as archive:
        # Copy only the pinned source tree (Git metadata is provenance, not build input).
        for member in archive.infolist():
            if not member.filename.startswith("string-cover/src/") or member.is_dir():
                continue
            destination = args.destination / "src" / Path(member.filename).name
            destination.parent.mkdir(exist_ok=True)
            destination.write_bytes(archive.read(member))
    source = args.destination / "src"
    substring_store = source / "SubstringStore.cpp"
    code = substring_store.read_text().replace("<boost/tr1/unordered_map.hpp>", "<unordered_map>")
    substring_store.write_text(code.replace("using namespace std::tr1;\n", ""))
    engine = source / "BranchAndBoundSolver.cpp"
    code = engine.read_text()
    marker = "best_solution = auto_solution;"
    assert code.count(marker) == 1
    engine.write_text(code.replace(marker, marker + INCUMBENT))
    driver = args.destination / "original_driver.cpp"
    shutil.copyfile(Path(__file__).with_name(driver.name), driver)
    subprocess.run(["g++", "-std=c++14", "-O3", "-Isrc", driver.name,
                    *(f"src/{name}.cpp" for name in SOURCES), "-o", "original-w2"],
                   cwd=args.destination, check=True)
