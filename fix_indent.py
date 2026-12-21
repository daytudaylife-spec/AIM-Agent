with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Fix line 1700-1704 area
    if i == 1700:  # Line 1701 (0-indexed 1700) is "        col_exp1, col_exp2 = st.columns(2)"
        new_lines.append(line)
        i += 1
        continue
    if i == 1701:  # Line 1702 (index 1701) is "        with col_exp1:"
        new_lines.append(line)
        i += 1
        # Next line 1702 should be indented to 12 spaces inside with col_exp1:
        while i < len(lines) and lines[i].strip() == '':
            new_lines.append(lines[i])
            i += 1
        if i < len(lines) and lines[i].startswith('        st.markdown('):
            new_lines.append('            ' + lines[i][8:])  # Indent to 12 spaces
            i += 1
            continue
        if i < len(lines) and lines[i].startswith('        # ===== CSV EXPORT ====='):
            new_lines.append('            ' + lines[i][8:])  # Indent to 12 spaces
            i += 1
            continue
    new_lines.append(line)
    i += 1

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Fixed indentation!")
