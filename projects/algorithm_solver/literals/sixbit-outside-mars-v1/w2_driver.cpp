// W2 transport for the original GPL-3.0-or-later Canzar/Marschall solver.
#include <stdexcept>
#include <fstream>
#include <memory>
#include <cstdint>
#include <string>
#include <vector>
#include "Solution.h"
#include "BoundProvider.h"
#include "BranchAndBoundSolver.h"
#include "LagrangianBoundProvider.h"

static uint32_t read_u32(std::istream &f) {
    uint32_t x = 0;
    for (unsigned j=0;j<4;j++) {
        const int c=f.get();
        if (c < 0) throw std::runtime_error("truncated binary input");
        x |= uint32_t(c) << (8*j);
    }
    return x;
}
static std::string read_string(std::istream &f) {
    uint32_t n=read_u32(f);
    if (!n || n > 10000000) throw std::runtime_error("invalid string length");
    std::string s(n, '\0');
    if (!f.read(&s[0],n)) throw std::runtime_error("truncated string");
    return s;
}
int main(int argc,char**argv) {
    if (argc!=2) return 2;
    std::ifstream f(argv[1],std::ios::binary);
    const uint32_t b=read_u32(f), e=read_u32(f);
    std::auto_ptr<std::vector<std::string>> blocks(new std::vector<std::string>);
    std::unordered_set<std::string> allowed;
    for (uint32_t j=0;j<b;j++) blocks->push_back(read_string(f));
    for (uint32_t j=0;j<e;j++) allowed.insert(read_string(f));
    if (f.peek()!=EOF || allowed.size()!=e) return 3;
    ProblemInstance instance(blocks);
    Multipliers multipliers(instance);
    LagrangianBoundProvider bounds(multipliers);
    // Exact upstream CLI defaults, not the provider constructor's root threshold.
    bounds.setParameters(2.0,5,30,0.5,0.125,0.001);
    BranchingRule<BranchAndBoundSolver::node_queue_t> order(instance,LOWER_BOUND);
    BranchAndBoundSolver solver(bounds,order);
    solver.setStatusIterations(100);
    solver.setMaxLength(160);
    solver.setMinLength(-1);
    solver.restrictEntries(allowed);
    auto result=solver.solve(instance);
    if (result.get()) std::cout << "OPTIMAL " << result->getScore() << std::endl;
    else std::cout << "INFEASIBLE" << std::endl;
}
