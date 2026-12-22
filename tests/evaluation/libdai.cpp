// Consume ordered dense factors. libDAI increments the first coordinate fastest.
#include <dai/jtree.h>
#include <iomanip>
#include <iostream>

int main() {
    using namespace dai;
    try {
        std::cin.exceptions(std::ios::failbit | std::ios::badbit);
        size_t count;
        std::cin >> count;
        std::vector<Factor> factors;
        while (count--) {
            size_t arity, size;
            std::cin >> arity;
            std::vector<Var> axes;
            while (arity--) {
                size_t label, states;
                std::cin >> label >> states;
                axes.emplace_back(label, states);
            }
            std::cin >> size;
            std::vector<Real> values(size);
            for (Real &v : values) std::cin >> v;
            std::reverse(axes.begin(), axes.end());
            factors.emplace_back(axes, values);
        }
        FactorGraph graph(factors);
        PropertySet options;
        options.set("updates", std::string("HUGIN"));
        options.set("maxmem", size_t(512) << 20);
        JTree tree(graph, options);
        tree.init();
        tree.run();
        std::cout << std::setprecision(17) << tree.logZ() << '\n';
        for (size_t i = 0; i < graph.nrVars(); ++i) {
            const Var &x = graph.var(i);
            Factor row = tree.belief(x);
            std::cout << x.label();
            for (size_t j = 0; j < x.states(); ++j) std::cout << ' ' << row[j];
            std::cout << '\n';
        }
    } catch (const std::exception &err) {
        std::cerr << err.what() << '\n';
        return 1;
    }
}
