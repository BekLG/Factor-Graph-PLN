#!/bin/sh
# Run from repository root with the pinned source checkout and cmeel-boost.
set -eu
src=.venv/libdai-source
out=.venv/libdai-build
rev=6df66a8ce7eb6f669bae933ab6ec35bbba56182f
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
boost=$(.venv/import-check/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib")+"/cmeel.prefix/include")')
mkdir -p "$out/tr1"
# This release uses the TR1 spelling removed from modern libc++.
printf '%s\n' '#include <unordered_map>' 'namespace std { namespace tr1 { using std::unordered_map; } }' > "$out/tr1/unordered_map"
gmp=${GMP_PREFIX:-/opt/homebrew}
for name in graph dag bipgraph varset daialg clustergraph factor factorgraph properties regiongraph util weightedgraph exceptions jtree adapter; do
    file="$src/src/$name.cpp"
    if [ "$name" = adapter ]; then file=tests/evaluation/libdai.cpp; fi
    if [ ! -f "$out/$name.o" ] || [ "$file" -nt "$out/$name.o" ]; then
        "${CXX:-c++}" -std=c++14 -O2 -I"$out" -I"$src/include" -I"$boost" -I"$gmp/include" -c "$file" -o "$out/$name.o"
    fi
done
"${CXX:-c++}" "$out"/*.o -L"$gmp/lib" -lgmpxx -lgmp -o "$out/jtree"
printf '%s\n' "$rev" > "$out/revision"
