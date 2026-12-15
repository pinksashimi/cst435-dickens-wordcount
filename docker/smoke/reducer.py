import itertools
import sys
pairs = (line.rstrip('\n').split('\t', 1) for line in sys.stdin)
for word, group in itertools.groupby(pairs, key=lambda p: p[0]):
    print(f'{word}\t{sum(int(p[1]) for p in group)}')
