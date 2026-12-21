with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find line 1699 (index 1698) which is blank, and line 1700 (index 1699) which is '# ===== CSV EXPORT ====='
# Insert col_exp1, col_exp2 = st.columns(2) and with col_exp1: between them

new_lines = []
inserted = False
for i, line in enumerate(lines):
    new_lines.append(line)
    # After line 1699 (blank line before CSV EXPORT comment), insert col_exp1 setup
    if i == 1698:  # Line 1699 (0-indexed 1698) is the blank line before CSV EXPORT
        new_lines.append('        col_exp1, col_exp2 = st.columns(2)\n')
        new_lines.append('        with col_exp1:\n')
        inserted = True

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print(f'Inserted col_exp1 block at line 1700: {inserted}')
