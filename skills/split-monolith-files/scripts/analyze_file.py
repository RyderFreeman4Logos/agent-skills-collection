#!/usr/bin/env python3
"""
Analyze file structure and provide split recommendations.

Usage:
    python analyze_file.py <file_path> [--threshold LINES]

Example:
    python analyze_file.py src/utils.ts --threshold 500
"""

import argparse
import re
import sys
from pathlib import Path
from collections import defaultdict


def analyze_file(file_path: Path, threshold: int = 1000):
    """Analyze file and provide split recommendations."""

    if not file_path.exists():
        print(f"Error: File not found: {file_path}", file=sys.stderr)
        sys.exit(1)

    try:
        content = file_path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        print(f"Error: Unable to decode file as UTF-8: {file_path}", file=sys.stderr)
        sys.exit(1)

    lines = content.split('\n')
    total_lines = len(lines)

    print(f"\n{'='*60}")
    print(f"File Analysis: {file_path}")
    print(f"{'='*60}")
    print(f"Total lines: {total_lines}")
    print(f"File size: {file_path.stat().st_size / 1024:.1f} KB")

    # Check if split is needed
    if total_lines < threshold:
        print(f"\n✓ File size is reasonable (< {threshold} lines), may not need splitting")
        return

    print(f"\n⚠ File exceeds {threshold} lines, consider splitting")

    # Analyze file structure
    analysis = {
        'functions': [],
        'classes': [],
        'imports': [],
        'comments': [],
        'blank_lines': 0
    }

    for i, line in enumerate(lines, 1):
        stripped = line.strip()

        # Count blank lines
        if not stripped:
            analysis['blank_lines'] += 1
            continue

        # Detect import statements
        if re.match(r'^(import|use|require|#include|from)\s', stripped):
            analysis['imports'].append((i, stripped[:60]))
            continue

        # Detect function definitions (multiple languages)
        func_patterns = [
            r'^(?:export\s+)?(?:async\s+)?(?:function\s+)?(\w+)\s*\(',  # JS/TS
            r'^(?:pub\s+)?(?:async\s+)?fn\s+(\w+)',  # Rust
            r'^def\s+(\w+)',  # Python
            r'^(?:func|func\s+\([^)]+\)\s+)?(\w+)\s*\(',  # Go
        ]
        for pattern in func_patterns:
            match = re.match(pattern, stripped)
            if match:
                analysis['functions'].append({
                    'name': match.group(1),
                    'line': i,
                    'signature': stripped[:80]
                })
                break

        # Detect class/struct definitions
        class_patterns = [
            r'^(?:export\s+)?(?:class|interface)\s+(\w+)',  # JS/TS
            r'^(?:pub\s+)?(?:struct|enum|trait)\s+(\w+)',  # Rust
            r'^class\s+(\w+)',  # Python
            r'^type\s+(\w+)\s+(?:struct|interface)',  # Go
        ]
        for pattern in class_patterns:
            match = re.match(pattern, stripped)
            if match:
                analysis['classes'].append({
                    'name': match.group(1),
                    'line': i,
                    'type': 'class/struct'
                })
                break

    # Output analysis results
    print(f"\n{'-'*60}")
    print("Structure Statistics:")
    print(f"{'-'*60}")
    print(f"  Import statements: {len(analysis['imports'])}")
    print(f"  Function definitions: {len(analysis['functions'])}")
    print(f"  Classes/structs: {len(analysis['classes'])}")
    print(f"  Blank lines: {analysis['blank_lines']}")

    # Suggest split strategies
    print(f"\n{'-'*60}")
    print("Split Recommendations:")
    print(f"{'-'*60}")

    if len(analysis['classes']) > 3:
        print(f"  • Split by class/struct: Found {len(analysis['classes'])} classes/structs")
        for cls in analysis['classes'][:5]:
            print(f"    - Line {cls['line']}: {cls['name']}")
        if len(analysis['classes']) > 5:
            print(f"    ... and {len(analysis['classes']) - 5} more")

    if len(analysis['functions']) > 10:
        print(f"\n  • Split by functional grouping: Found {len(analysis['functions'])} functions")

        # Try to group by prefix
        prefixes = defaultdict(list)
        for func in analysis['functions']:
            name = func['name']
            # Extract common prefixes
            for prefix in ['get', 'set', 'is', 'has', 'can', 'should',
                          'create', 'update', 'delete', 'find', 'load', 'save',
                          'parse', 'format', 'validate', 'convert',
                          'handle', 'process', 'on']:
                if name.lower().startswith(prefix):
                    prefixes[prefix].append(func)
                    break
            else:
                prefixes['other'].append(func)

        print(f"\n    Grouping by naming prefix:")
        for prefix, funcs in sorted(prefixes.items(), key=lambda x: -len(x[1])):
            if len(funcs) > 1:
                print(f"      {prefix}*: {len(funcs)} functions")

    # Detect possible domain boundaries
    print(f"\n  • Possible domain boundaries (based on import analysis):")
    domains = defaultdict(list)
    for line_num, imp in analysis['imports']:
        imp_lower = imp.lower()
        if any(x in imp_lower for x in ['http', 'fetch', 'axios', 'request']):
            domains['network'].append(imp)
        elif any(x in imp_lower for x in ['fs', 'file', 'path', 'dir']):
            domains['filesystem'].append(imp)
        elif any(x in imp_lower for x in ['date', 'time', 'moment', 'chrono']):
            domains['datetime'].append(imp)
        elif any(x in imp_lower for x in ['crypto', 'hash', 'encrypt', 'auth']):
            domains['security'].append(imp)
        elif any(x in imp_lower for x in ['db', 'sql', 'mongo', 'redis', 'cache']):
            domains['database'].append(imp)

    for domain, items in domains.items():
        print(f"      {domain}: {len(items)} related imports")

    # Output suggested file structure
    print(f"\n{'-'*60}")
    print("Suggested Split Structure:")
    print(f"{'-'*60}")

    base_name = file_path.stem
    parent = file_path.parent

    if len(analysis['classes']) > 1:
        print(f"{parent}/{base_name}/")
        print(f"  ├── index.ts (or mod.rs/lib.rs)  # Re-export")
        for cls in analysis['classes'][:4]:
            print(f"  ├── {cls['name'].lower()}.ts")
        if len(analysis['classes']) > 4:
            print(f"  └── ...")
    elif len(analysis['functions']) > 10:
        print(f"{parent}/{base_name}/")
        print(f"  ├── index.ts  # Re-export")
        print(f"  ├── core.ts   # Core/common functions")
        print(f"  ├── utils.ts  # Helper functions")
        print(f"  └── advanced.ts  # Advanced/rarely-used features")

    print(f"\n{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(
        description='Analyze file structure and provide split recommendations for monolithic files'
    )
    parser.add_argument('file', help='File path to analyze')
    parser.add_argument(
        '--threshold', '-t',
        type=int,
        default=1000,
        help='Line threshold for splitting (default: 1000)'
    )

    args = parser.parse_args()
    analyze_file(Path(args.file), args.threshold)


if __name__ == '__main__':
    main()
