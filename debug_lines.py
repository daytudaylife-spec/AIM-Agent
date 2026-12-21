with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
for i, line in enumerate(lines[1475:1656], start=1476):
    print(f'{i}: {repr(line.encode("ascii", "replace").decode("ascii"))}')
