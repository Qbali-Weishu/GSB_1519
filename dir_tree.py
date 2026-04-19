#!/usr/bin/env python3
"""
Directory Structure Tree Generator
A command-line tool to generate directory structure diagrams in multiple formats.
"""

import argparse
import fnmatch
import sys
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import List, Set, Dict, Any, Optional, Tuple


DEFAULT_EXCLUDE_PATTERNS = [
    '.git',
    'node_modules',
    '__pycache__',
    '.DS_Store',
    '*.pyc',
    '*.pyo',
    '*.pyd',
]


class DirectoryTree:
    """Directory tree generator with multiple output formats."""
    
    def __init__(
        self,
        root_dir: str,
        exclude_patterns: List[str] = None,
        no_default_excludes: bool = False,
        show_size: bool = False,
        show_mtime: bool = False,
        follow_symlinks: bool = False
    ):
        self.root_dir = Path(root_dir).resolve()
        self.no_default_excludes = no_default_excludes
        self.show_size = show_size
        self.show_mtime = show_mtime
        self.follow_symlinks = follow_symlinks
        
        self.exclude_patterns: List[str] = []
        if not no_default_excludes:
            self.exclude_patterns.extend(DEFAULT_EXCLUDE_PATTERNS)
        if exclude_patterns:
            self.exclude_patterns.extend(exclude_patterns)
        
        self._visited_paths: Set[Path] = set()
        self._size_cache: Dict[Path, int] = {}
        
    def _should_exclude(self, path: Path) -> bool:
        """Check if path should be excluded based on patterns."""
        name = path.name
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(name, pattern):
                return True
        return False
    
    def _get_file_info(self, path: Path) -> str:
        """Get file information string (size, mtime) with proper formatting."""
        info_parts = []
        
        try:
            stat_result = path.stat()
            
            if path.is_dir():
                if self.show_size:
                    size_visited: Set[Path] = set()
                    size = self._get_dir_size_cached(path, size_visited)
                    info_parts.append(f"[{self._format_size(size)}]")
            else:
                if self.show_size:
                    size = stat_result.st_size
                    info_parts.append(f"[{self._format_size(size)}]")
            
            if self.show_mtime:
                mtime = datetime.fromtimestamp(stat_result.st_mtime)
                info_parts.append(f"[{mtime.strftime('%Y-%m-%d %H:%M:%S')}]")
        except (PermissionError, OSError):
            info_parts.append("[access denied]")
        
        return " ".join(info_parts)
    
    def _get_dir_size_cached(self, path: Path, size_visited: Set[Path]) -> int:
        """Calculate directory size with caching and cycle protection.
        
        Uses separate size_visited set to avoid interfering with traversal.
        """
        resolved_path = path.resolve()
        
        if resolved_path in self._size_cache:
            return self._size_cache[resolved_path]
        
        if resolved_path in size_visited:
            return 0
        
        size_visited.add(resolved_path)
        
        total = 0
        try:
            for item in path.iterdir():
                try:
                    if item.is_symlink() and not self.follow_symlinks:
                        continue
                    if self._should_exclude(item):
                        continue
                    
                    item_resolved = item.resolve()
                    if item_resolved in size_visited:
                        continue
                    
                    if item.is_file():
                        total += item.stat().st_size
                    elif item.is_dir():
                        total += self._get_dir_size_cached(item, size_visited)
                except (PermissionError, OSError):
                    continue
        except (PermissionError, OSError):
            pass
        
        self._size_cache[resolved_path] = total
        return total
    
    def _format_size(self, size: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
    
    def _safe_resolve(self, path: Path) -> Optional[Path]:
        """Safely resolve path, checking for cycles."""
        try:
            if path.is_symlink():
                if not self.follow_symlinks:
                    return None
                resolved = path.resolve()
            else:
                resolved = path.resolve()
            
            if resolved in self._visited_paths:
                return None
            return resolved
        except (OSError, ValueError):
            return None
    
    def _get_sorted_children(self, current_dir: Path) -> List[Path]:
        """Get sorted directory children, excluding filtered items and checking for cycles."""
        try:
            children = list(current_dir.iterdir())
        except (PermissionError, OSError):
            return []
        
        filtered = []
        for item in children:
            if self._should_exclude(item):
                continue
            
            if item.is_symlink():
                if not self.follow_symlinks:
                    filtered.append(item)
                    continue
                try:
                    resolved = item.resolve()
                    if resolved in self._visited_paths:
                        continue
                except (OSError, ValueError):
                    continue
            
            filtered.append(item)
        
        filtered.sort(key=lambda x: (not x.is_dir(), x.name.lower()))
        return filtered
    
    def generate_text_tree(self) -> str:
        """Generate ASCII text tree representation (iterative implementation)."""
        self._visited_paths.clear()
        self._size_cache.clear()
        
        lines = [f"{self.root_dir}/"]
        self._visited_paths.add(self.root_dir)
        
        stack: List[Tuple[Path, str]] = []
        
        initial_children = self._get_sorted_children(self.root_dir)
        
        for i in range(len(initial_children) - 1, -1, -1):
            item = initial_children[i]
            is_last = i == len(initial_children) - 1
            stack.append((item, "", is_last))
        
        while stack:
            item, parent_prefix, is_last = stack.pop()
            
            connector = "└── " if is_last else "├── "
            
            info = self._get_file_info(item)
            name_str = f"{item.name}/" if item.is_dir() else item.name
            if info:
                name_str = f"{name_str} {info}"
            
            lines.append(f"{parent_prefix}{connector}{name_str}")
            
            if item.is_dir():
                resolved = self._safe_resolve(item)
                if resolved:
                    self._visited_paths.add(resolved)
                    
                    children = self._get_sorted_children(item)
                    if children:
                        extension = "    " if is_last else "│   "
                        new_prefix = parent_prefix + extension
                        
                        for i in range(len(children) - 1, -1, -1):
                            child = children[i]
                            child_is_last = i == len(children) - 1
                            stack.append((child, new_prefix, child_is_last))
        
        return "\n".join(lines)
    
    def generate_markdown_list(self) -> str:
        """Generate Markdown nested list representation (iterative implementation)."""
        self._visited_paths.clear()
        self._size_cache.clear()
        
        lines = [f"- **{self.root_dir.name}/**"]
        self._visited_paths.add(self.root_dir)
        
        stack: List[Tuple[Path, str]] = []
        
        initial_children = self._get_sorted_children(self.root_dir)
        
        for i in range(len(initial_children) - 1, -1, -1):
            stack.append((initial_children[i], "  "))
        
        while stack:
            item, indent = stack.pop()
            
            info = self._get_file_info(item)
            
            if item.is_dir():
                name_str = f"**{item.name}/**"
            else:
                name_str = item.name
            
            if info:
                name_str = f"{name_str} {info}"
            
            lines.append(f"{indent}- {name_str}")
            
            if item.is_dir():
                resolved = self._safe_resolve(item)
                if resolved:
                    self._visited_paths.add(resolved)
                    
                    children = self._get_sorted_children(item)
                    if children:
                        new_indent = indent + "  "
                        
                        for i in range(len(children) - 1, -1, -1):
                            stack.append((children[i], new_indent))
        
        return "\n".join(lines)
    
    def generate_graphviz_dot(self) -> str:
        """Generate Graphviz DOT representation with deterministic ordering."""
        self._visited_paths.clear()
        self._size_cache.clear()
        
        lines = [
            "digraph DirectoryTree {",
            "    rankdir=TB;",
            "    node [shape=box, style=filled];",
            "    edge [arrowhead=none];",
            "",
            f'    node0 [label="{self._escape_dot_label(self.root_dir.name)}/", fillcolor="#e6f3ff"];'
        ]
        
        node_counter = 1
        node_map: Dict[Path, int] = {self.root_dir: 0}
        self._visited_paths.add(self.root_dir)
        
        queue = deque([(self.root_dir, 0)])
        
        while queue:
            current_dir, parent_id = queue.popleft()
            
            filtered_items = self._get_sorted_children(current_dir)
            
            for item in filtered_items:
                info = self._get_file_info(item)
                
                if item.is_dir():
                    label = f"{item.name}/"
                    fillcolor = "#e6f3ff"
                else:
                    label = item.name
                    fillcolor = "#ffffff"
                
                if info:
                    label = f"{label}\\n{info}"
                
                node_id = node_counter
                node_counter += 1
                node_map[item] = node_id
                
                lines.append(
                    f'    node{node_id} [label="{self._escape_dot_label(label)}", fillcolor="{fillcolor}"];'
                )
                lines.append(f'    node{parent_id} -> node{node_id};')
                
                if item.is_dir():
                    resolved = self._safe_resolve(item)
                    if resolved:
                        self._visited_paths.add(resolved)
                        queue.append((item, node_id))
        
        lines.append("}")
        return "\n".join(lines)
    
    def _escape_dot_label(self, label: str) -> str:
        """Escape special characters for DOT labels."""
        return label.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def main():
    """Main entry point for the command-line tool."""
    parser = argparse.ArgumentParser(
        description="Generate directory structure diagrams in multiple formats.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Default exclude patterns: {', '.join(DEFAULT_EXCLUDE_PATTERNS)}

Examples:
  # Generate text tree (default)
  python dir_tree.py /path/to/directory
  
  # Generate markdown list with size and mtime
  python dir_tree.py /path/to/directory -f markdown -s -m
  
  # Generate graphviz DOT
  python dir_tree.py /path/to/directory -f dot -o tree.dot
  
  # Add custom excludes (appended to defaults)
  python dir_tree.py /path/to/directory -e "*.log" -e "temp*"
  
  # Disable default excludes, use only custom excludes
  python dir_tree.py /path/to/directory --no-default -e "*.pyc"
  
  # Follow symbolic links (with automatic cycle detection)
  python dir_tree.py /path/to/directory -l
        """
    )
    
    parser.add_argument(
        "directory",
        help="Root directory to scan"
    )
    
    parser.add_argument(
        "-f", "--format",
        choices=["text", "markdown", "dot"],
        default="text",
        help="Output format: 'text' for ASCII tree, 'markdown' for nested list, 'dot' for Graphviz (default: text)"
    )
    
    parser.add_argument(
        "-e", "--exclude",
        action="append",
        default=[],
        help="Exclude patterns (appended to defaults, can be used multiple times). Supports glob patterns"
    )
    
    parser.add_argument(
        "--no-default",
        action="store_true",
        help="Disable default exclude patterns. Use with -e to specify only your own excludes"
    )
    
    parser.add_argument(
        "-s", "--size",
        action="store_true",
        help="Show file/directory sizes (cached for performance)"
    )
    
    parser.add_argument(
        "-m", "--mtime",
        action="store_true",
        help="Show last modification times"
    )
    
    parser.add_argument(
        "-l", "--follow-symlinks",
        action="store_true",
        help="Follow symbolic links (with automatic cycle detection)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Write output to file instead of stdout"
    )
    
    args = parser.parse_args()
    
    root_path = Path(args.directory)
    if not root_path.exists():
        print(f"Error: Directory '{args.directory}' does not exist.", file=sys.stderr)
        return 1
    
    if not root_path.is_dir():
        print(f"Error: '{args.directory}' is not a directory.", file=sys.stderr)
        return 1
    
    tree = DirectoryTree(
        root_dir=args.directory,
        exclude_patterns=args.exclude,
        no_default_excludes=args.no_default,
        show_size=args.size,
        show_mtime=args.mtime,
        follow_symlinks=args.follow_symlinks
    )
    
    if args.format == "text":
        output = tree.generate_text_tree()
    elif args.format == "markdown":
        output = tree.generate_markdown_list()
    elif args.format == "dot":
        output = tree.generate_graphviz_dot()
    else:
        print(f"Error: Unknown format '{args.format}'", file=sys.stderr)
        return 1
    
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(output)
            print(f"Output written to: {args.output}")
        except IOError as e:
            print(f"Error writing to file: {e}", file=sys.stderr)
            return 1
    else:
        print(output)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
