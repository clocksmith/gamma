#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <algorithm>
#include <string>
#include <vector>
#include "Solution.h"
#include "BoundProvider.h"
#include "BranchAndBoundSolver.h"
#include "LagrangianBoundProvider.h"

class W2Weights : public WeightFunction {
    const std::vector<std::string>& programs;
    const double excluded;
public:
    W2Weights(const std::vector<std::string>& inputs, double cost) : programs(inputs), excluded(cost) {}
    double getWeight(std::string word) const {
        if (word.size() > 160 || std::find(programs.begin(), programs.end(), word) != programs.end()) return excluded;
        int codepoints = 0;
        for (size_t offset = 0; offset < word.size(); ++codepoints) {
            const unsigned char lead = word[offset];
            const size_t width = lead < 0x80 ? 1 : lead < 0xc2 ? 0
                : lead < 0xe0 ? 2 : lead < 0xf0 ? 3 : lead < 0xf5 ? 4 : 0;
            if (!width || offset + width > word.size()) return excluded;
            for (size_t part = 1; part < width; ++part)
                if ((static_cast<unsigned char>(word[offset + part]) & 0xc0) != 0x80) return excluded;
            offset += width;
        }
        if (codepoints == 1) return 1;
        int hits = 0;
        for (const auto& program : programs) {
            if (program.find(word) != std::string::npos && ++hits == 2) return 1;
        }
        return excluded;
    }
    bool isInteger() const { return true; }
};

int main(int argc, char **argv) {
    std::auto_ptr<std::vector<std::string>> programs(new std::vector<std::string>());
    size_t total_bytes = 0;
    for (int arg = 1; arg < argc; ++arg) {
        std::ifstream file(argv[arg], std::ios::binary);
        if (!file.is_open()) return 2;
        std::string input((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
        if (input.empty()) return 2;
        if (std::find(programs->begin(), programs->end(), input) != programs->end()) return 2;
        total_bytes += input.size();
        programs->push_back(input);
    }
    if (programs->empty()) return 2;
    ProblemInstance instance(programs);
    W2Weights weights(instance.getStrings(), total_bytes + 1);
    instance.cacheWeights(weights);
    Multipliers multipliers(instance);
    LagrangianBoundProvider provider(multipliers);
    provider.setParameters(2, 5, 30, 0.5, 0.125, 0.001);
    BranchingRule<BranchAndBoundSolver::node_queue_t> branch(instance, LOWER_BOUND);
    BranchAndBoundSolver solver(provider, branch);
    solver.setMinLength(-1);
    solver.setMaxLength(160);
    solver.setStatusIterations(100);
    std::auto_ptr<Solution> solution = solver.solve(instance);
    if (!solution.get()) { std::cout << "NO_SOLUTION\n"; return 0; }
    std::cout << "SCORE " << solution->getScore() << '\n';
    const auto& selected = solution->getSubstrings();
    for (size_t i = selected.find_first(); i != boost::dynamic_bitset<>::npos; i = selected.find_next(i)) {
        std::cout << "ENTRY ";
        const std::string word = instance.getSubstrings().getSubstring(i);
        for (unsigned char byte : word) {
            const char* hex = "0123456789abcdef";
            std::cout << hex[byte >> 4] << hex[byte & 15];
        }
        std::cout << '\n';
    }
}
