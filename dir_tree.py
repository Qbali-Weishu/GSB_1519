#!/usr/bin/env python3
"""
Directory Structure Tree Generator
A command-line tool to generate directory structure diagrams in multiple formats.
"""

import os
import argparse
import fnmatch
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple, Set


class DirectoryTree:
    """Directory tree generator with multiple output formats."""
    
    def __init__(
        self,
        root_dir: str,
        exclude_patterns: List[str] = None,
        show_size: bool = False,
        show_mtime: bool = False,
        follow_symlinks: bool = False
    ):
        self.root_dir = Path(root_dir).resolve()
        self.exclude_patterns = exclude_patterns or []
        self.show_size = show_size
        self.show_mtime = show_mtime
        self.follow_symlinks = follow_symlinks
        
    def _should_exclude(self, path: Path) -> bool:
        """Check if path should be excluded based on patterns."""
        name = path.name
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(name, pattern):
                return True
        return False
    
    def _get_file_info(self, path: Path) -> str:
        """Get file information string (size, mtime)."""
        info_parts = []
        
        try:
            if path.is_dir():
                if self.show_size:
                    size = self._get_dir_size(path)
                    info_parts.append(f"[{self._format_size(size)}]")
            else:
                if self.show_size:
                    size = path.stat().st_size
                    info_parts.append(f"[{self._format_size(size)}]")
            
            if self.show_mtime:
                mtime = datetime.fromtimestamp(path.stat().st_mtime)
                info_parts.append(f"[{mtime.strftime('%Y-%m-%d %H:%M:%S')}]")
        except (PermissionError, OSError):
            info_parts.append("[access denied]")
        
        return " ".join(info_parts)
    
    def _get_dir_size(self, path: Path) -> int:
        """Calculate total directory size recursively."""
        total = 0
        try:
            for item in path.iterdir():
                if item.is_file() and not item.is_symlink():
                    total += item.stat().st_size
                elif item.is_dir() and (self.follow_symlinks or not item.is_symlink()):
                    total += self._get_dir_size(item)
        except (PermissionError, OSError):
            pass
        return total
    
    def _format_size(self, size: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
    
    def generate_text_tree(self) -> str:
        """Generate ASCII text tree representation."""
        lines = [str(self.root_dir)]
        self._generate_text_tree_recursive(self.root_dir, "", lines)
        return "\n".join(lines)
    
    def _generate_text_tree_recursive(
        self, 
        current_dir: Path, 
        prefix: str, 
        lines: List[str]
    ):
        """Recursive helper for text tree generation."""
        try:
            items = sorted(current_dir.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        except (PermissionError, OSError):
            lines.append(f"{prefix}└── [access denied]")
            return
        
        filtered_items = [item for item in items if not self._should_exclude(item)]
        
        for i, item in enumerate(filtered_items):
            is_last = i == len(filtered_items) - 1
            connector = "└── " if is_last else "├── "
            
            info = self._get_file_info(item)
            name_str = f"{item.name}/" if item.is_dir() else item.name
            if info:
                name_str = f"{name_str} {info}"
            
            lines.append(f"{prefix}{connector}{name_str}")
            
            if item.is_dir() and (self.follow_symlinks or not item.is_symlink()):
                extension = "    " if is_last else "│   "
                self._generate_text_tree_recursive(item, prefix + extension, lines)
    
    def generate_markdown_list(self) -> str:
        """Generate Markdown nested list representation."""
        lines = [f"- **{self.root_dir.name}/**"]
        self._generate_markdown_recursive(self.root_dir, "  ", lines)
        return "\n".join(lines)
    
    def _generate_markdown_recursive(
        self, 
        current_dir: Path, 
        indent: str, 
        lines: List[str]
    ):
        """Recursive helper for markdown list generation."""
        try:
            items = sorted(current_dir.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        except (PermissionError, OSError):
            lines.append(f"{indent}- [access denied]")
            return
        
        filtered_items = [item for item in items if not self._should_exclude(item)]
        
        for item in filtered_items:
            info = self._get_file_info(item)
            
            if item.is_dir():
                name_str = f"**{item.name}/**"
            else:
                name_str = item.name
            
            if info:
                name_str = f"{name_str} {info}"
            
            lines.append(f"{indent}- {name_str}")
            
            if item.is_dir() and (self.follow_symlinks or not item.is_symlink()):
                self._generate_markdown_recursive(item, indent + "  ", lines)
    
    def generate_graphviz_dot(self) -> str:
        """Generate Graphviz DOT representation."""
        lines = [
            "digraph DirectoryTree {",
            "    rankdir=TB;",
            "    node [shape=box, style=filled];",
            "    edge [arrowhead=none];",
            "",
            f'    node0 [label="{self._escape_dot_label(self.root_dir.name)}/", fillcolor="#e6f3ff"];'
        ]
        
        node_counter = 1
        node_map = {self.root_dir: 0}
        
        node_counter = self._generate_graphviz_recursive(
            self.root_dir, node_counter, node_map, lines
        )
        
        lines.append("}")
        return "\n".join(lines)
    
    def _generate_graphviz_recursive(
        self, 
        current_dir: Path, 
        node_counter: int, 
        node_map: dict, 
        lines: List[str]
    ) -> int:
        """Recursive helper for graphviz DOT generation."""
        try:
            items = sorted(current_dir.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        except (PermissionError, OSError):
            return node_counter
        
        filtered_items = [item for item in items if not self._should_exclude(item)]
        parent_id = node_map[current_dir]
        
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
            
            if item.is_dir() and (self.follow_symlinks or not item.is_symlink()):
                node_counter = self._generate_graphviz_recursive(item, node_counter, node_map, lines)
        
        return node_counter
    
    def _escape_dot_label(self, label: str) -> str:
        """Escape special characters for DOT labels."""
        return label.replace('"', '\\"').replace('\n', '\\n')


def main():
    """Main entry point for the command-line tool."""
    parser = argparse.ArgumentParser(
        description="Generate directory structure diagrams in multiple formats.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate text tree
  python dir_tree.py /path/to/directory
  
  # Generate markdown list with size info
  python dir_tree.py /path/to/directory -f markdown -s
  
  # Generate graphviz DOT with custom excludes
  python dir_tree.py /path/to/directory -f dot -e .git -e node_modules -e "*.pyc"
  
  # Full output with all info
  python dir_tree.py /path/to/directory -f text -s -m -e .git -e __pycache__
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
        help="Exclude patterns (can be used multiple times). Supports glob patterns like '*.log', '.git', 'node_modules'"
    )
    
    parser.add_argument(
        "-s", "--size",
        action="store_true",
        help="Show file/directory sizes"
    )
    
    parser.add_argument(
        "-m", "--mtime",
        action="store_true",
        help="Show last modification times"
    )
    
    parser.add_argument(
        "-l", "--follow-symlinks",
        action="store_true",
        help="Follow symbolic links (use with caution to avoid cycles)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Write output to file instead of stdout"
    )
    
    import sys
    
    args = parser.parse_args()
    
    root_path = Path(args.directory)
    if not root_path.exists():
        print(f"Error: Directory '{args.directory}' does not exist.", file=sys.stderr)
        return 1
    
    if not root_path.is_dir():
        print(f"Error: '{args.directory}' is not a directory.", file=sys.stderr)
        return 1
    
    default_excludes = ['.git', 'node_modules', '__pycache__', '.DS_Store', '*.pyc', '*.pyo', '*.pyd']
    exclude_patterns = args.exclude if args.exclude else default_excludes
    
    tree = DirectoryTree(
        root_dir=args.directory,
        exclude_patterns=exclude_patterns,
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
    exit(main())
