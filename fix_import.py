with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the line with "===== CSV EXPORT =====" and insert col_exp1, col_exp2 before it
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    new_lines.append(line)
    if '# ===== CSV EXPORT =====' in line:
        # Insert col_exp1 line before this comment
        new_lines.append('        col_exp1, col_exp2 = st.columns(2)\n')
        new_lines.append('        with col_exp1:\n')
    i += 1

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Fixed!")