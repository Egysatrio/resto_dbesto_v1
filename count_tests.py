import os
import ast

paths = [
    r'D:\resto_dbesto\apps\accounts',
    r'D:\resto_dbesto\apps\kitchen',
    r'D:\resto_dbesto\apps\inventory',
    r'D:\resto_dbesto\apps\reports',
    r'D:\resto_dbesto\apps\menus',
]

for path in paths:
    test_count = 0
    for root, dirs, files in os.walk(path):
        for f in files:
            if f.endswith('tests.py'):
                full_path = os.path.join(root, f)
                with open(full_path, 'r', encoding='utf-8') as fh:
                    content = fh.read()
                    count = sum(1 for line in content.split('\n') if 'def test_' in line)
                    test_count += count
                    print(f'{full_path}: {test_count} tests')
                test_count = 0

print(f'\nTotal: test counts per module')
"