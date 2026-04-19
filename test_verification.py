#!/usr/bin/env python3
"""
Test verification script for directory tree generator.
Runs the tool with various formats and verifies output correctness.
"""

import fnmatch
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Set, Dict, Any, Tuple
from dataclasses import dataclass


@dataclass
class TestResult:
    """Test result data class."""
    test_name: str
    passed: bool
    message: str
    details: Dict[str, Any] = None


class DirectoryTreeTester:
    """Test harness for the directory tree generator."""
    
    def __init__(self, script_path: Path, test_dir: Path, expected_structure: Dict[str, Any]):
        self.script_path = script_path
        self.test_dir = test_dir
        self.expected_structure = expected_structure
        self.results: List[TestResult] = []
        
    def run_command(self, args: List[str]) -> Tuple[int, str, str]:
        """Run the dir_tree script and capture output."""
        cmd = [sys.executable, str(self.script_path)] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=self.script_path.parent
        )
        return result.returncode, result.stdout, result.stderr
    
    def get_all_items(self, structure: Dict[str, Any], exclude_defaults: bool = True) -> Set[Tuple[str, str]]:
        """Extract all (name, type) pairs from expected structure recursively."""
        items = set()
        
        def traverse(node: Dict[str, Any]):
            items.add((node["name"], node["type"]))
            for child in node.get("children", []):
                if exclude_defaults and self._is_excluded(child["name"]):
                    continue
                traverse(child)
        
        traverse(structure)
        return items
    
    def get_items_with_paths(self, structure: Dict[str, Any]) -> Dict[str, str]:
        """Extract path -> type mapping from expected structure."""
        path_map = {}
        
        def traverse(node: Dict[str, Any], parent_path: str = ""):
            if parent_path:
                full_path = f"{parent_path}/{node['name']}"
            else:
                full_path = node['name']
            path_map[full_path] = node['type']
            
            for child in node.get("children", []):
                traverse(child, full_path)
        
        traverse(structure)
        return path_map
    
    DEFAULT_EXCLUDE_PATTERNS = [
        '.git', 'node_modules', '__pycache__', '.DS_Store',
    ]
    
    def _is_excluded(self, name: str) -> bool:
        """Check if name matches default exclude patterns."""
        for pattern in self.DEFAULT_EXCLUDE_PATTERNS:
            if fnmatch.fnmatch(name, pattern):
                return True
        if name.endswith('.pyc') or name.endswith('.pyo') or name.endswith('.pyd'):
            return True
        return False
    
    def _filter_expected_items(self, items: Set[Tuple[str, str]]) -> Set[Tuple[str, str]]:
        """Filter out items that should be excluded by default."""
        import fnmatch
        return {(name, item_type) for name, item_type in items if not self._is_excluded(name)}
    
    def parse_text_tree(self, output: str) -> Set[Tuple[str, str]]:
        """Parse text tree output and extract (name, type) pairs."""
        items = set()
        lines = output.strip().split('\n')
        
        if not lines:
            return items
        
        root_line = lines[0]
        root_name = Path(root_line).name
        items.add((root_name, "directory"))
        
        tree_pattern = re.compile(r'^[│├└─\s]+(.+)$')
        
        for line in lines[1:]:
            match = tree_pattern.match(line)
            if match:
                name_part = match.group(1)
                
                if '[' in name_part:
                    name_part = name_part.split('[')[0].strip()
                
                if name_part.endswith('/'):
                    name = name_part[:-1]
                    item_type = "directory"
                else:
                    name = name_part
                    item_type = "file"
                
                if name:
                    items.add((name, item_type))
        
        return items
    
    def parse_markdown_list(self, output: str) -> Set[Tuple[str, str]]:
        """Parse markdown list output and extract (name, type) pairs."""
        items = set()
        lines = output.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            
            if line.startswith('- **') and line.endswith('/**'):
                name = line[4:-3]
                items.add((name, "directory"))
            elif line.startswith('- **'):
                match = re.match(r'^- \*\*(.+?)\*\*', line)
                if match:
                    name = match.group(1)
                    if name.endswith('/'):
                        name = name[:-1]
                        items.add((name, "directory"))
            elif line.startswith('- '):
                rest = line[2:]
                if '[' in rest:
                    rest = rest.split('[')[0].strip()
                
                if '**' in rest:
                    match = re.match(r'\*\*(.+?)\*\*', rest)
                    if match:
                        name = match.group(1)
                        if name.endswith('/'):
                            name = name[:-1]
                            items.add((name, "directory"))
                else:
                    name = rest.strip()
                    if name:
                        items.add((name, "file"))
        
        return items
    
    def parse_dot_file(self, output: str) -> Set[Tuple[str, str]]:
        """Parse Graphviz DOT output and extract (name, type) pairs."""
        items = set()
        
        node_pattern = re.compile(r'node\d+ \[label="(.+?)"')
        
        for match in node_pattern.finditer(output):
            label = match.group(1)
            
            label = label.replace(r'\n', '\n')
            first_line = label.split('\n')[0]
            
            if first_line.endswith('/'):
                name = first_line[:-1]
                item_type = "directory"
            else:
                name = first_line
                item_type = "file"
            
            if name:
                items.add((name, item_type))
        
        return items
    
    def test_text_format(self) -> TestResult:
        """Test text tree format output."""
        test_name = "Text Tree Format"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        expected_items = self.get_all_items(self.expected_structure)
        actual_items = self.parse_text_tree(stdout)
        
        missing = expected_items - actual_items
        extra = actual_items - expected_items
        
        passed = len(missing) == 0 and len(extra) == 0
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Found {len(actual_items)} items, expected {len(expected_items)}" if passed else "Mismatch in items",
            details={
                "missing": list(missing),
                "extra": list(extra),
                "sample_output": stdout[:500] if len(stdout) > 500 else stdout
            }
        )
    
    def test_markdown_format(self) -> TestResult:
        """Test markdown list format output."""
        test_name = "Markdown List Format"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "markdown"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        expected_items = self.get_all_items(self.expected_structure)
        actual_items = self.parse_markdown_list(stdout)
        
        missing = expected_items - actual_items
        extra = actual_items - expected_items
        
        passed = len(missing) == 0 and len(extra) == 0
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Found {len(actual_items)} items, expected {len(expected_items)}" if passed else "Mismatch in items",
            details={
                "missing": list(missing),
                "extra": list(extra),
                "sample_output": stdout[:500] if len(stdout) > 500 else stdout
            }
        )
    
    def test_dot_format(self) -> TestResult:
        """Test Graphviz DOT format output."""
        test_name = "Graphviz DOT Format"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "dot"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        expected_items = self.get_all_items(self.expected_structure)
        actual_items = self.parse_dot_file(stdout)
        
        missing = expected_items - actual_items
        extra = actual_items - expected_items
        
        passed = len(missing) == 0 and len(extra) == 0
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=f"Found {len(actual_items)} items, expected {len(expected_items)}" if passed else "Mismatch in items",
            details={
                "missing": list(missing),
                "extra": list(extra),
                "sample_output": stdout[:500] if len(stdout) > 500 else stdout
            }
        )
    
    def test_exclude_git(self) -> TestResult:
        """Test that .git directory is excluded by default."""
        test_name = "Exclude .git Directory (Default)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        actual_items = self.parse_text_tree(stdout)
        
        git_present = any(name == ".git" for name, _ in actual_items)
        
        passed = not git_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message=".git correctly excluded" if passed else ".git should have been excluded",
            details={"git_present": git_present}
        )
    
    def test_exclude_node_modules(self) -> TestResult:
        """Test that node_modules directory is excluded by default."""
        test_name = "Exclude node_modules Directory (Default)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        actual_items = self.parse_text_tree(stdout)
        
        nm_present = any(name == "node_modules" for name, _ in actual_items)
        react_present = any(name == "react" for name, _ in actual_items)
        
        passed = not nm_present and not react_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="node_modules correctly excluded" if passed else "node_modules should have been excluded",
            details={
                "node_modules_present": nm_present,
                "react_present": react_present
            }
        )
    
    def test_exclude_pycache(self) -> TestResult:
        """Test that __pycache__ directories are excluded by default."""
        test_name = "Exclude __pycache__ Directories (Default)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        actual_items = self.parse_text_tree(stdout)
        
        pycache_present = any(name == "__pycache__" for name, _ in actual_items)
        pyc_present = any(name.endswith(".pyc") for name, _ in actual_items)
        
        passed = not pycache_present and not pyc_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="__pycache__ and .pyc files correctly excluded" if passed else "__pycache__ should have been excluded",
            details={
                "__pycache__present": pycache_present,
                ".pyc_present": pyc_present
            }
        )
    
    def test_custom_exclude_pattern(self) -> TestResult:
        """Test custom exclude patterns with -e flag."""
        test_name = "Custom Exclude Patterns (-e flag)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "-e", "logs",
            "-e", "*.log",
            "-e", "*.bak"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        actual_items = self.parse_text_tree(stdout)
        
        logs_dir_present = any(name == "logs" for name, _ in actual_items)
        log_files_present = any(name.endswith(".log") for name, _ in actual_items)
        bak_files_present = any(name.endswith(".bak") for name, _ in actual_items)
        
        passed = not logs_dir_present and not log_files_present and not bak_files_present
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Custom exclude patterns working correctly" if passed else "Custom exclude patterns failed",
            details={
                "logs_dir_present": logs_dir_present,
                "log_files_present": log_files_present,
                "bak_files_present": bak_files_present
            }
        )
    
    def test_size_display(self) -> TestResult:
        """Test that -s flag shows file sizes."""
        test_name = "Size Display (-s flag)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "-s"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        size_pattern = re.compile(r'\[\d+(\.\d+)?\s+(B|KB|MB|GB|TB)\]')
        
        has_size_info = size_pattern.search(stdout) is not None
        
        passed = has_size_info
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Size information displayed" if passed else "Size information not found",
            details={
                "sample_output": stdout[:300] if len(stdout) > 300 else stdout
            }
        )
    
    def test_mtime_display(self) -> TestResult:
        """Test that -m flag shows modification times."""
        test_name = "Modification Time Display (-m flag)"
        
        returncode, stdout, stderr = self.run_command([
            str(self.test_dir),
            "-f", "text",
            "-m"
        ])
        
        if returncode != 0:
            return TestResult(
                test_name=test_name,
                passed=False,
                message=f"Command failed with code {returncode}",
                details={"stderr": stderr}
            )
        
        mtime_pattern = re.compile(r'\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\]')
        
        has_mtime_info = mtime_pattern.search(stdout) is not None
        
        passed = has_mtime_info
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Modification time displayed" if passed else "Modification time not found",
            details={
                "sample_output": stdout[:300] if len(stdout) > 300 else stdout
            }
        )
    
    def test_output_to_file(self) -> TestResult:
        """Test that -o flag writes output to file."""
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
                return TestResult(
                    test_name=test_name,
                    passed=False,
                    message=f"Command failed with code {returncode}",
                    details={"stderr": stderr}
                )
            
            if not output_path.exists():
                return TestResult(
                    test_name=test_name,
                    passed=False,
                    message="Output file was not created",
                    details={}
                )
            
            file_content = output_path.read_text(encoding='utf-8')
            
            if len(file_content) < 10:
                return TestResult(
                    test_name=test_name,
                    passed=False,
                    message="Output file is empty",
                    details={"content": file_content}
                )
            
            actual_items = self.parse_text_tree(file_content)
            
            passed = len(actual_items) > 0
            
            return TestResult(
                test_name=test_name,
                passed=passed,
                message="Output written to file correctly" if passed else "Output file content is invalid",
                details={
                    "file_path": str(output_path),
                    "items_found": len(actual_items)
                }
            )
        finally:
            if output_path.exists():
                output_path.unlink()
    
    def test_invalid_directory(self) -> TestResult:
        """Test error handling for non-existent directory."""
        test_name = "Invalid Directory Error Handling"
        
        non_existent = self.test_dir.parent / "nonexistent_directory_12345"
        
        returncode, stdout, stderr = self.run_command([
            str(non_existent),
            "-f", "text"
        ])
        
        passed = returncode != 0 and ("does not exist" in stderr or "not exist" in stderr.lower())
        
        return TestResult(
            test_name=test_name,
            passed=passed,
            message="Correctly handles non-existent directory" if passed else "Error handling failed",
            details={
                "returncode": returncode,
                "stderr": stderr
            }
        )
    
    def run_all_tests(self) -> List[TestResult]:
        """Run all test cases."""
        tests = [
            self.test_text_format,
            self.test_markdown_format,
            self.test_dot_format,
            self.test_exclude_git,
            self.test_exclude_node_modules,
            self.test_exclude_pycache,
            self.test_custom_exclude_pattern,
            self.test_size_display,
            self.test_mtime_display,
            self.test_output_to_file,
            self.test_invalid_directory,
        ]
        
        results = []
        for test_func in tests:
            print(f"Running: {test_func.__doc__ or test_func.__name__}")
            result = test_func()
            results.append(result)
            status = "✓ PASS" if result.passed else "✗ FAIL"
            print(f"  {status}: {result.message}")
            if not result.passed and result.details:
                print(f"    Details: {result.details}")
            print()
        
        self.results = results
        return results
    
    def print_summary(self):
        """Print test summary."""
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        
        print("=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print(f"Total tests: {total}")
        print(f"Passed:      {passed}")
        print(f"Failed:      {total - passed}")
        print()
        
        if total - passed > 0:
            print("Failed tests:")
            for result in self.results:
                if not result.passed:
                    print(f"  - {result.test_name}")
                    print(f"    {result.message}")
        
        print("=" * 60)
        
        return passed == total


def main():
    """Main entry point."""
    base_dir = Path(__file__).parent
    script_path = base_dir / "dir_tree.py"
    test_dir = base_dir / "test_structure"
    structure_file = base_dir / "expected_structure.json"
    
    if not script_path.exists():
        print(f"Error: Script not found at {script_path}")
        return 1
    
    if not test_dir.exists():
        print(f"Error: Test directory not found at {test_dir}")
        print("Please run create_test_structure.py first.")
        return 1
    
    if not structure_file.exists():
        print(f"Error: Expected structure file not found at {structure_file}")
        print("Please run create_test_structure.py first.")
        return 1
    
    with open(structure_file, 'r', encoding='utf-8') as f:
        expected_structure = json.load(f)
    
    print("=" * 60)
    print("DIRECTORY TREE GENERATOR - TEST SUITE")
    print("=" * 60)
    print()
    
    tester = DirectoryTreeTester(script_path, test_dir, expected_structure)
    tester.run_all_tests()
    all_passed = tester.print_summary()
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    exit(main())
