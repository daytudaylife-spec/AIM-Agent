with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
with open('debug3_out.txt', 'w', encoding='utf-8') as f:
    for i in range(1470, 1480):
        f.write(f'{i+1}: {repr(lines[i])}\n')
