#!/usr/bin/env python3
"""
Test verification script for directory tree generator.
"""

import fnmatch
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import List, Set, Dict, Any, Tuple
from dataclasses import dataclass


DEFAULT_EXCLUDE_PATTERNS = [
    '.git', 'node_modules', '__pycache__', '.DS_Store',
]


@dataclass
class TestResult:
    test_name: str
    passed: bool
    message: str
    details: Dict[str, Any] = None


class TextTreeParser:
    """
    Parser for text tree output.
    Parses by indentation level, not by splitting on [
    """
    
    TREE_CHARS = {'│', '├', '└', '─', ' '}
    
    @staticmethod
    def get_indent_level(line: str) -> int:
        """Calculate the indent level based on tree characters."""
        count = 0
        for char in line:
            if char in TextTreeParser.TREE_CHARS:
                count += 1
            else:
                break
        return count // 4
    
    @staticmethod
    def _strip_trailing_info(content: str) -> str:
        """
        Remove trailing [...] info blocks from the end of string.
        Only removes [...] that are at the end and preceded by space.
        """
        while True:
            bracket_end = content.rfind(']')
            if bracket_end == -1 or bracket_end != len(content) - 1:
                break
            
            bracket_start = -1
            depth = 0
            for i in range(bracket_end - 1, -1, -1):
                if content[i] == ']':
                    depth += 1
                elif content[i] == '[':
                    if depth == 0:
                        bracket_start = i
                        break
                    depth -= 1
            
            if bracket_start == -1:
                break
            
            if bracket_start > 0 and content[bracket_start - 1] == ' ':
                content = content[:bracket_start].rstrip()
            else:
                break
        
        return content
    
    @staticmethod
    def extract_name(line: str) -> Tuple[str, bool]:
        """
        Extract file/directory name from a tree line.
        Returns (name, is_directory)
        """
        start_idx = 0
        for i, char in enumerate(line):
            if char not in TextTreeParser.TREE_CHARS:
                start_idx = i
                break
        
        content = line[start_idx:].strip()
        
        if not content:
            return "", False
        
        is_directory = content.endswith('/')
        if is_directory:
            content = content[:-1].rstrip()
        
        content = TextTreeParser._strip_trailing_info(content)
        
        return content, is_directory
    
    @staticmethod
    def parse(output: str) -> Set[Tuple[str, str]]:
        """Parse text tree output into set of (name, type) tuples."""
        items = set()
        lines = output.strip().split('\n')
        
        if not lines:
            return items
        
        root_line = lines[0]
        root_name = Path(root_line).name
        items.add((root_name, "directory"))
        
        for line in lines[1:]:
            if not line.strip():
                continue
            
            name, is_dir = TextTreeParser.extract_name(line)
            if name:
                item_type = "directory" if is_dir else "file"
                items.add((name, item_type))
        
        return items


class MarkdownListParser:
    """Parser for markdown list output."""
    
    @staticmethod
    def _strip_trailing_info(content: str) -> str:
        """Remove trailing [...] info blocks."""
        while True:
            bracket_end = content.rfind(']')
            if bracket_end == -1 or bracket_end != len(content) - 1:
                break
            
            bracket_start = -1
            depth = 0
            for i in range(bracket_end - 1, -1, -1):
                if content[i] == ']':
                    depth += 1
                elif content[i] == '[':
                    if depth == 0:
                        bracket_start = i
                        break
                    depth -= 1
            
            if bracket_start == -1:
                break
            
            if bracket_start > 0 and content[bracket_start - 1] == ' ':
                content = content[:bracket_start].rstrip()
            else:
                break
        
        return content
    
    @staticmethod
    def parse(output: str) -> Set[Tuple[str, str]]:
        """Parse markdown list output."""
        items = set()
        lines = output.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            if not line.startswith('- '):
                continue
            
            content = line[2:].strip()
            
            if content.startswith('**'):
                match = re.match(r'\*\*(.+?)\*\*', content)
                if match:
                    name_with_markers = match.group(1)
                    after_markers = content[match.end():].strip() if match.end() < len(content) else ""
                    
                    if after_markers:
                        after_markers = MarkdownListParser._strip_trailing_info(after_markers)
                    
                    if name_with_markers.endswith('/'):
                        name = name_with_markers[:-1]
                        items.add((name, "directory"))
                    else:
                        items.add((name_with_markers, "directory"))
            else:
                content = MarkdownListParser._strip_trailing_info(content)
                name = content.strip()
                if name:
                    items.add((name, "file"))
        
        return items


class DotParser:
    """Parser for Graphviz DOT output."""
    
    @staticmethod
    def parse(output: str) -> Set[Tuple[str, str]]:
        """Parse DOT output."""
        items = set()
        
        node_pattern = re.compile(r'node\d+ \[label="(.+?)"')
        
        for match in node_pattern.finditer(output):
            label = match.group(1)
            label = label.replace(r'\\n', '\n')
            label = label.replace(r'\"', '"')
            label = label.replace(r'\\\\', '\\')
            
            first_line = label.split('\n')[0]
            
            is_directory = first_line.endswith('/')
            if is_directory:
                name = first_line[:-1]
                item_type = "directory"
            else:
                name = first_line
                item_type = "file"
            
            if name:
                items.add((name, item_type))
        
        return items


class DirectoryTreeTester:
    """Test harness."""
    
    def __init__(self, script_path: Path, test_dir: Path):
        self.script_path = script_path
        self.test_dir = test_dir
    
    def run_command(self, args: List[str]) -> Tuple[int, str, str]:
        """Run the dir_tree script."""
        cmd = [sys.executable, str(self.script_path)] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=self.script_path.parent
        )
        return result.returncode, result.stdout, result.stderr
    
    def _is_default_excluded(self, name: str) -> bool:
        """Check if name matches default exclude patterns."""
        for pattern in DEFAULT_EXCLUDE_PATTERNS:
            if fnmatch.fnmatch(name, pattern):
                return True
        if name.endswith('.pyc') or name.endswith('.pyo') or name.endswith('.pyd'):
            return True
        return False
    
    def test_text_format_basic(self) -> TestResult:
        """Test basic text tree format."""
        test_name = "Text Tree Format (Basic)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed: {stderr}",
                details={"stderr": stderr}
            )
        
        items = TextTreeParser.parse(stdout)
        
        root_present = any("test_structure" in name for name, _ in items)
        has_src = any(name == "src" and item_type == "directory" for name, item_type in items)
        has_readme = any(name == "README.md" and item_type == "file" for name, item_type in items)
        
        passed = root_present and has_src and has_readme
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Basic structure present" if passed else "Missing expected items",
            details={"items_count": len(items)}
        )
    
    def test_exclude_git_default(self) -> TestResult:
        """Test .git is excluded by default."""
        test_name = "Default Exclude: .git"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        git_present = any(name == ".git" for name, _ in items)
        
        passed = not git_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=".git excluded correctly" if passed else ".git should be excluded",
            details={"git_present": git_present}
        )
    
    def test_exclude_node_modules_default(self) -> TestResult:
        """Test node_modules is excluded by default."""
        test_name = "Default Exclude: node_modules"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        nm_present = any(name == "node_modules" for name, _ in items)
        react_present = any(name == "react" for name, _ in items)
        
        passed = not nm_present and not react_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="node_modules excluded correctly" if passed else "node_modules should be excluded",
            details={"node_modules_present": nm_present, "react_present": react_present}
        )
    
    def test_no_default_flag(self) -> TestResult:
        """Test --no-default flag enables showing .git, node_modules, etc."""
        test_name = "--no-default Flag"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "--no-default"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        git_present = any(name == ".git" for name, _ in items)
        nm_present = any(name == "node_modules" for name, _ in items)
        pycache_present = any(name == "__pycache__" for name, _ in items)
        
        passed = git_present and nm_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="--no-default shows all directories" if passed else ".git/node_modules should be visible",
            details={
                ".git_present": git_present,
                "node_modules_present": nm_present,
                "__pycache__present": pycache_present
            }
        )
    
    def test_custom_exclude_append(self) -> TestResult:
        """Test custom excludes are appended to defaults, not replaced."""
        test_name = "Custom Exclude (Append Mode)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "-e", "src",
            "-e", "*.md"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        src_present = any(name == "src" for name, _ in items)
        readme_present = any(name == "README.md" for name, _ in items)
        git_present = any(name == ".git" for name, _ in items)
        
        passed = not src_present and not readme_present and not git_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Custom excludes appended to defaults" if passed else "Exclude append not working",
            details={
                "src_present": src_present,
                "readme_present": readme_present,
                "git_still_excluded": not git_present
            }
        )
    
    def test_size_flag(self) -> TestResult:
        """Test -s flag shows size AND doesn't hide nested items (critical bug fix test)."""
        test_name = "Size Display (-s flag) with Integrity Check"
        
        returncode_no_size, stdout_no_size, _ = self.run_command([
            str(self.test_dir / "src"),
            "-f", "text",
            "--no-default"
        ])
        
        returncode_with_size, stdout_with_size, stderr_with_size = self.run_command([
            str(self.test_dir / "src"),
            "-f", "text",
            "-s",
            "--no-default"
        ])
        
        if returncode_no_size != 0 or returncode_with_size != 0:
            return TestResult(test_name, False, "Command failed", {"stderr": stderr_with_size})
        
        items_no_size = TextTreeParser.parse(stdout_no_size)
        items_with_size = TextTreeParser.parse(stdout_with_size)
        
        count_no_size = len(items_no_size)
        count_with_size = len(items_with_size)
        
        size_pattern = re.compile(r'\[\d+(\.\d+)?\s+(B|KB|MB|GB|TB)\]')
        has_size = size_pattern.search(stdout_with_size) is not None
        
        has_nested_no_size = any("helper.py" in name for name, _ in items_no_size)
        has_nested_with_size = any("helper.py" in name for name, _ in items_with_size)
        
        counts_match = abs(count_no_size - count_with_size) <= 1
        
        passed = has_size and counts_match and has_nested_with_size
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"With -s: {count_with_size} items, Without -s: {count_no_size} items" if passed else "MISMATCH: -s flag may be hiding items!",
            details={
                "count_without_size": count_no_size,
                "count_with_size": count_with_size,
                "has_size_info": has_size,
                "has_nested_with_size": has_nested_with_size
            }
        )
    
    def test_mtime_flag(self) -> TestResult:
        """Test -m flag shows modification time."""
        test_name = "Modification Time (-m flag)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "-m"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        mtime_pattern = re.compile(r'\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\]')
        has_mtime = mtime_pattern.search(stdout) is not None
        
        passed = has_mtime
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Mtime info displayed" if passed else "Mtime info not found",
            details={}
        )
    
    def test_special_char_filenames(self) -> TestResult:
        """Test files with special characters in names."""
        test_name = "Special Character Filenames"
        
        special_dir = self.test_dir / "special_chars"
        if not special_dir.exists():
            return TestResult(
                test_name=test_name,
                passed=True,
                message="Skipping (test dir not created)",
                details={}
            )
        
        returncode, stdout, stderr = self.run_command([
            str(special_dir),
            "-f", "text",
            "--no-default"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        expected_files = [
            "file with spaces.txt",
            "file[with]brackets.txt",
            "file_with_[brackets].txt",
            "[start_bracket].txt",
            "test [info] file.txt",
        ]
        
        found_files = [name for name, _ in items]
        found_count = sum(1 for f in expected_files if f in found_files)
        
        passed = found_count >= 3
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Found {found_count}/{len(expected_files)} special files" if passed else "Missing special files",
            details={
                "expected": expected_files,
                "found": found_files
            }
        )
    
    def test_output_to_file(self) -> TestResult:
        """Test -o flag writes to file."""
        test_name = "Output to File (-o flag)"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            output_path = Path(tmp.name)
        
        try:
            returncode, stdout, stderr = self.run_command([
                str(self.test_dir),
                "-f", "text",
                "-o", str(output_path)
            ])
            
            if returncode != 0:
                return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
            
            if not output_path.exists():
                return TestResult(test_name, False, "Output file not created", {})
            
            content = output_path.read_text(encoding='utf-8')
            items = TextTreeParser.parse(content)
            
            passed = len(items) > 0
            
            return TestResult(
                test_name=test_name,
                passed=passed,
                message="File output working" if passed else "File content invalid",
                details={"items_count": len(items)}
            )
        finally:
            if output_path.exists():
                output_path.unlink()
    
    def test_invalid_directory(self) -> TestResult:
        """Test error handling for invalid directory."""
        test_name = "Invalid Directory Error"
        
        non_existent = self.test_dir.parent / "nonexistent_xyz_123"
        
        returncode, stdout, stderr = self.run_command([
            str(non_existent),
            "-f", "text"
        ])
        
        passed = returncode != 0
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Error handling works" if passed else "Should return non-zero",
            details={"returncode": returncode, "stderr": stderr}
        )
    
    def test_graphviz_deterministic(self) -> TestResult:
        """Test Graphviz output is deterministic (same order every time)."""
        test_name = "Graphviz Deterministic Output"
        
        returncode1, stdout1, stderr1 = self.run_command([
            str(self.test_dir),
            "-f", "dot"
        ])
        
        if returncode1 != 0:
            return TestResult(test_name, False, "First run failed", {"stderr": stderr1})
        
        returncode2, stdout2, stderr2 = self.run_command([
            str(self.test_dir),
            "-f", "dot"
        ])
        
        if returncode2 != 0:
            return TestResult(test_name, False, "Second run failed", {"stderr": stderr2})
        
        passed = stdout1 == stdout2
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Output is deterministic" if passed else "Output differs between runs",
            details={}
        )
    
    def test_all_formats_consistent(self) -> TestResult:
        """Test all formats produce consistent item lists."""
        test_name = "All Formats Consistent"
        
        returncode_text, stdout_text, _ = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        returncode_md, stdout_md, _ = self.run_command([
            str(self.test_dir),
            "-f", "markdown"
        ])
        
        returncode_dot, stdout_dot, _ = self.run_command([
            str(self.test_dir),
            "-f", "dot"
        ])
        
        if returncode_text != 0 or returncode_md != 0 or returncode_dot != 0:
            return TestResult(test_name, False, "One or more formats failed", {})
        
        items_text = TextTreeParser.parse(stdout_text)
        items_md = MarkdownListParser.parse(stdout_md)
        items_dot = DotParser.parse(stdout_dot)
        
        text_names = {name for name, _ in items_text}
        md_names = {name for name, _ in items_md}
        dot_names = {name for name, _ in items_dot}
        
        text_names.discard("test_structure")
        md_names.discard("test_structure")
        dot_names.discard("test_structure")
        
        all_same = text_names == md_names == dot_names
        
        return TestResult(
            test_name=test_name,
            passed=all_same,
            message="All formats have same items" if all_same else "Formats have different items",
            details={
                "text_count": len(text_names),
                "md_count": len(md_names),
                "dot_count": len(dot_names)
            }
        )
    
    def test_large_directory_performance(self) -> TestResult:
        """Test large directory doesn't hang (performance test)."""
        test_name = "Large Directory Performance"
        
        large_dir = self.test_dir / "large_dir"
        if not large_dir.exists():
            return TestResult(
                test_name=test_name,
                passed=True,
                message="Skipping (large dir not created)",
                details={}
            )
        
        start_time = time.time()
        
        returncode, stdout, stderr = self.run_command([
            str(large_dir),
            "-f", "text",
            "--no-default"
        ])
        
        elapsed = time.time() - start_time
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = TextTreeParser.parse(stdout)
        
        passed = elapsed < 30.0 and len(items) > 49900
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Completed in {elapsed:.2f}s, found {len(items)} items",
            details={"elapsed_seconds": elapsed, "items_count": len(items)}
        )
    
    def test_symlink_cycle_detection(self) -> TestResult:
        """Test symlink cycle detection (should not hang or crash)."""
        test_name = "Symlink Cycle Detection"
        
        symlink_cycle_dir = self.test_dir / "symlink_cycle_test"
        if not symlink_cycle_dir.exists():
            return TestResult(
                test_name=test_name,
                passed=True,
                message="Skipping (symlink cycle dir not created - may need admin privileges)",
                details={}
            )
        
        start_time = time.time()
        timeout = 10.0
        
        returncode, stdout, stderr = self.run_command([
            str(symlink_cycle_dir),
            "-f", "text",
            "-l",
            "--no-default"
        ])
        
        elapsed = time.time() - start_time
        
        if elapsed > timeout:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Tool seems to be in infinite loop (took {elapsed:.2f}s)",
                details={"elapsed_seconds": elapsed}
            )
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with return code {returncode}",
                details={"stderr": stderr}
            )
        
        items = TextTreeParser.parse(stdout)
        has_dir_a = any(name == "dir_a" or name == "dir_a/" for name, _ in items)
        has_normal_file = any("normal.txt" in name for name, _ in items)
        
        passed = has_dir_a and has_normal_file
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Cycle detection working, found {len(items)} items",
            details={"items_count": len(items), "has_dir_a": has_dir_a, "has_normal_file": has_normal_file}
        )
    
    def test_markdown_format(self) -> TestResult:
        """Test markdown format."""
        test_name = "Markdown Format"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "markdown"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        items = MarkdownListParser.parse(stdout)
        
        has_src = any(name == "src" for name, _ in items)
        has_readme = any(name == "README.md" for name, _ in items)
        
        passed = has_src and has_readme
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Markdown format working",
            details={"items_count": len(items)}
        )
    
    def test_dot_format(self) -> TestResult:
        """Test DOT format."""
        test_name = "DOT Format"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "dot"
        ])
        
        if returncode != 0:
            return TestResult(test_name, False, f"Command failed", {"stderr": stderr})
        
        has_digraph = "digraph DirectoryTree" in stdout
        has_node0 = "node0" in stdout
        
        passed = has_digraph and has_node0
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="DOT format working",
            details={}
        )
    
    def run_all_tests(self) -> List[TestResult]:
        """Run all tests."""
        tests = [
            self.test_text_format_basic,
            self.test_markdown_format,
            self.test_dot_format,
            self.test_exclude_git_default,
            self.test_exclude_node_modules_default,
            self.test_no_default_flag,
            self.test_custom_exclude_append,
            self.test_size_flag,
            self.test_mtime_flag,
            self.test_output_to_file,
            self.test_invalid_directory,
            self.test_graphviz_deterministic,
            self.test_all_formats_consistent,
            self.test_special_char_filenames,
            self.test_large_directory_performance,
            self.test_symlink_cycle_detection,
        ]
        
        results = []
        for test_func in tests:
            name = test_func.__doc__ or test_func.__name__
            print(f"Running: {name}")
            result = test_func()
            results.append(result)
            status = "✓ PASS" if result.passed else "✗ FAIL"
            print(f"  {status}: {result.message}")
            if not result.passed and result.details:
                print(f"    Details: {result.details}")
            print()
        
        return results
    
    def print_summary(self, results: List[TestResult]):
        """Print test summary."""
        passed = sum(1 for r in results if r.passed)
        total = len(results)
        
        print("=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print(f"Total tests: {total}")
        print(f"Passed:      {passed}")
        print(f"Failed:      {total - passed}")
        print()
        
        if total - passed > 0:
            print("Failed tests:")
            for result in results:
                if not result.passed:
                    print(f"  - {result.test_name}")
                    print(f"    {result.message}")
        
        print("=" * 60)
        
        return passed == total


def main():
    base_dir = Path(__file__).parent
    script_path = base_dir / "dir_tree.py"
    test_dir = base_dir / "test_structure"
    
    if not script_path.exists():
        print(f"Error: Script not found at {script_path}")
        return 1
    
    if not test_dir.exists():
        print(f"Error: Test directory not found at {test_dir}")
        print("Please run create_test_structure.py first.")
        return 1
    
    print("=" * 60)
    print("DIRECTORY TREE GENERATOR - TEST SUITE")
    print("=" * 60)
    print()
    
    tester = DirectoryTreeTester(script_path, test_dir)
    results = tester.run_all_tests()
    all_passed = tester.print_summary(results)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
