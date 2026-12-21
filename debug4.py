with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
with open('debug4_out.txt', 'w', encoding='utf-8') as f:
    for i in range(1476, 1700):
        f.write(f'{i+1}: {repr(lines[i])}\n')
