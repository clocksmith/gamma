// Training-only pair selection. Input is the train slice, output the vocabulary wire.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <iterator>
#include <set>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    const int v = std::stoi(argv[1]);
    const bool gain = std::string(argv[2]) == "bits-inspired-gain-per-byte";
    if ((!gain && std::string(argv[2]) != "bpe-occurrence") || v < 257 || v > 1024)
        return 1;
    std::vector<int> ids;
    for (int c; (c = std::cin.get()) != EOF;) {
        if (ids.size() == 2000000) return 1;
        ids.push_back(c);
    }
    std::vector<std::string> words;
    for (int i = 0; i < 256; ++i) words.emplace_back(1, static_cast<char>(i));
    std::set<std::string> added;
    std::vector<int> counts(v * v), active;
    while (static_cast<int>(words.size()) < v) {
        // Each run contributes floor(n/2) self pairs and one outgoing edge.
        for (size_t i = 0, j; i < ids.size(); i = j) {
            for (j = i + 1; j < ids.size() && ids[i] == ids[j]; ++j) {}
            if (j - i > 1) {
                int p = ids[i] * v + ids[i];
                if (!counts[p]) active.push_back(p);
                counts[p] += static_cast<int>((j - i) / 2);
            }
            if (j < ids.size()) {
                int p = ids[i] * v + ids[j];
                if (!counts[p]++) active.push_back(p);
            }
        }
        int best = -1, num = 0, den = 1;
        std::string literal;
        for (int p : active) {
            int n = counts[p];
            counts[p] = 0;
            const auto &a = words[p / v], &b = words[p % v];
            if (a.size() + b.size() > 16) continue;
            int d = gain ? 1 + static_cast<int>(a.size() + b.size()) : 1;
            int diff = n * den - num * d;
            if (diff < 0) continue;
            auto s = a + b;
            if (added.count(s)) continue;
            if (diff == 0 && (s > literal || (s == literal && p >= best))) continue;
            best = p;
            literal = s;
            num = n;
            den = d;
        }
        active.clear();
        if (best < 0) return 2;
        size_t out = 0;
        for (size_t i = 0; i < ids.size(); ++i) {
            if (i + 1 < ids.size() && ids[i] == best / v && ids[i+1] == best % v) {
                ids[out++] = static_cast<int>(words.size());
                ++i;
            } else {
                ids[out++] = ids[i];
            }
        }
        ids.resize(out);
        words.push_back(literal);
        added.insert(literal);
    }
    std::cout.put(static_cast<char>(v & 255)).put(static_cast<char>(v >> 8));
    for (int i = 256; i < v; ++i)
        std::cout.put(static_cast<char>(words[i].size())) << words[i];
    return !std::cout;
}
