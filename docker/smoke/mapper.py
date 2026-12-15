import re
import sys
for line in sys.stdin:
    for word in re.findall(r'[a-z]+', line.lower()):
        print(f'{word}\t1')
