with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix lines around index 1700 (0-indexed)
# Line 1700 (index 1699): col_exp1, col_exp2 = st.columns(2) - OK
# Line 1701 (index 1700): with col_exp1: - OK  
# Line 1702 (index 1701): st.markdown(...) - should be indented to 12 spaces inside with col_exp1:
# Line 1704 (index 1703): # ===== CSV EXPORT ===== - should be indented to 12 spaces inside with col_exp1:

new_lines = []
i = 0
while i < len(lines):
    if i == 1701:  # Index 1701 is line 1702: st.markdown('</div>', ...) at 8 spaces
        # Indent to 12 spaces inside with col_exp1:
        new_lines.append('            ' + lines[i].strip() + '\n')
        i += 1
        continue
    elif i == 1703:  # Index 1703 is line 1704: # ===== CSV EXPORT ===== at 8 spaces
        new_lines.append('            ' + lines[i].strip() + '\n')
        i += 1
        continue
    else:
        new_lines.append(lines[i])
        i += 1

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Fixed indentation!")
