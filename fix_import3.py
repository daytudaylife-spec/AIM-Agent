with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find line 1699 (index 1698) which is blank, and line 1700 (index 1699) which is col_exp1 line
# The issue is lines 1700-1704 have wrong indentation
# Line 1700 (index 1699): col_exp1, col_exp2 = st.columns(2) - OK at 8 spaces
# Line 1701 (index 1700): with col_exp1: - OK at 8 spaces  
# Line 1702 (index 1701): st.markdown('</div>', ...) - WRONG at 8 spaces, should be 12 spaces inside with col_exp1:
# Line 1703 (index 1702): blank
# Line 1704 (index 1703): # ===== CSV EXPORT ===== - WRONG at 8 spaces, should be inside with col_exp1:
# Line 1705 (index 1704): st.download_button( - OK at 12 spaces inside with col_exp1:

# Find line 1700 (index 1699) which is "# ===== CSV EXPORT ====="
new_lines = []
inserted = False
for i, line in enumerate(lines):
    new_lines.append(line)
    # After line 1700 (index 1699) which is "# ===== CSV EXPORT ====="
    if i == 1699 and '# ===== CSV EXPORT =====' in line:
        new_lines.append('        col_exp1, col_exp2 = st.columns(2)\n')
        new_lines.append('        with col_exp1:\n')
        inserted = True

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print(f'Inserted col_exp1 block at line 1700: {inserted}')
