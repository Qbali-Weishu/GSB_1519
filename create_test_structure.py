#!/usr/bin/env python3
"""
Create complex test directory structure for testing the directory tree generator.
"""

import os
import time
from pathlib import Path
from typing import List, Dict, Any


def create_test_structure(base_path: Path) -> Dict[str, Any]:
    """
    Create a complex test directory structure.
    
    Returns a dictionary describing the expected structure for verification.
    """
    structure = {
        "name": base_path.name,
        "path": str(base_path),
        "type": "directory",
        "children": []
    }
    
    # Level 1: Create top-level directories
    dirs_level1 = [
        "src",
        "tests",
        "docs",
        "node_modules",
        ".git",
        "assets",
        "config",
        "logs"
    ]
    
    for dir_name in dirs_level1:
        dir_path = base_path / dir_name
        dir_path.mkdir(parents=True, exist_ok=True)
        
        dir_info = {
            "name": dir_name,
            "path": str(dir_path),
            "type": "directory",
            "children": []
        }
        structure["children"].append(dir_info)
    
    # Create files in root
    root_files = [
        ("README.md", "# Project\n\nThis is a test project."),
        ("setup.py", "from setuptools import setup\n\nsetup()"),
        (".gitignore", "node_modules/\n*.pyc\n__pycache__/"),
        ("package.json", '{"name": "test", "version": "1.0.0"}'),
        ("main.py", "print('Hello World')\n"),
        ("config.yaml", "setting: value\n")
    ]
    
    for file_name, content in root_files:
        file_path = base_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        structure["children"].append(file_info)
    
    # src directory - deeper nested structure
    src_path = base_path / "src"
    src_children = []
    
    # src subdirectories
    src_subdirs = [
        "utils",
        "models",
        "views",
        "controllers",
        "__pycache__"
    ]
    
    for subdir in src_subdirs:
        subdir_path = src_path / subdir
        subdir_path.mkdir(parents=True, exist_ok=True)
        
        subdir_info = {
            "name": subdir,
            "path": str(subdir_path),
            "type": "directory",
            "children": []
        }
        src_children.append(subdir_info)
    
    # src files
    src_files = [
        ("__init__.py", ""),
        ("app.py", "from .utils import helper\n\ndef run():\n    helper()\n"),
        ("constants.py", "PI = 3.14159\n")
    ]
    
    for file_name, content in src_files:
        file_path = src_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        src_children.append(file_info)
    
    # src/utils directory
    utils_path = src_path / "utils"
    utils_children = []
    
    utils_files = [
        ("__init__.py", ""),
        ("helper.py", "def helper():\n    print('Helper function')\n"),
        ("logger.py", "import logging\n\nlogger = logging.getLogger()\n"),
        ("validator.py", "def validate(data):\n    return True\n")
    ]
    
    for file_name, content in utils_files:
        file_path = utils_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        utils_children.append(file_info)
    
    # Add utils children to src/utils
    for child in src_children:
        if child["name"] == "utils":
            child["children"] = utils_children
            break
    
    # src/models directory
    models_path = src_path / "models"
    models_children = []
    
    models_files = [
        ("__init__.py", ""),
        ("user.py", "class User:\n    def __init__(self, name):\n        self.name = name\n"),
        ("product.py", "class Product:\n    def __init__(self, id):\n        self.id = id\n"),
        ("order.py", "class Order:\n    pass\n")
    ]
    
    for file_name, content in models_files:
        file_path = models_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        models_children.append(file_info)
    
    # Add models children
    for child in src_children:
        if child["name"] == "models":
            child["children"] = models_children
            break
    
    # src/__pycache__ directory - with .pyc files
    pycache_path = src_path / "__pycache__"
    pycache_files = [
        ("app.cpython-39.pyc", b"\x00\x01\x02\x03"),
        ("utils.cpython-39.pyc", b"\x04\x05\x06\x07")
    ]
    
    for file_name, content in pycache_files:
        file_path = pycache_path / file_name
        file_path.write_bytes(content)
    
    # Update src children in structure
    for child in structure["children"]:
        if child["name"] == "src":
            child["children"] = src_children
            break
    
    # tests directory
    tests_path = base_path / "tests"
    tests_children = []
    
    tests_files = [
        ("__init__.py", ""),
        ("test_app.py", "import pytest\n\ndef test_app():\n    assert True\n"),
        ("test_utils.py", "import pytest\n\nfrom src.utils import helper\n\ndef test_helper():\n    pass\n"),
        ("conftest.py", "import pytest\n\n@pytest.fixture\ndef setup():\n    pass\n")
    ]
    
    for file_name, content in tests_files:
        file_path = tests_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        tests_children.append(file_info)
    
    for child in structure["children"]:
        if child["name"] == "tests":
            child["children"] = tests_children
            break
    
    # docs directory
    docs_path = base_path / "docs"
    docs_children = []
    
    docs_files = [
        ("index.md", "# Documentation\n\nWelcome to the docs.\n"),
        ("API.md", "# API Reference\n\n## Endpoints\n\n- GET /api/users\n"),
        ("INSTALL.md", "# Installation\n\n1. Clone repo\n2. Install dependencies\n"),
        ("CHANGELOG.md", "# Changelog\n\n## v1.0.0\n- Initial release\n")
    ]
    
    for file_name, content in docs_files:
        file_path = docs_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        docs_children.append(file_info)
    
    # docs subdirectory: images
    images_path = docs_path / "images"
    images_path.mkdir(parents=True, exist_ok=True)
    
    images_children = []
    images_files = [
        ("logo.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"),
        ("screenshot.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF")
    ]
    
    for file_name, content in images_files:
        file_path = images_path / file_name
        file_path.write_bytes(content)
        
        file_info = {
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        }
        images_children.append(file_info)
    
    docs_children.append({
        "name": "images",
        "path": str(images_path),
        "type": "directory",
        "children": images_children
    })
    
    for child in structure["children"]:
        if child["name"] == "docs":
            child["children"] = docs_children
            break
    
    # node_modules directory (should be excluded by default)
    node_modules_path = base_path / "node_modules"
    nm_children = []
    
    nm_packages = ["react", "lodash", "express"]
    for pkg in nm_packages:
        pkg_path = node_modules_path / pkg
        pkg_path.mkdir(parents=True, exist_ok=True)
        
        pkg_files = [
            ("package.json", f'{{"name": "{pkg}"}}'),
            ("index.js", f"module.exports = '{pkg}';\n")
        ]
        
        pkg_children = []
        for file_name, content in pkg_files:
            file_path = pkg_path / file_name
            file_path.write_text(content, encoding='utf-8')
            
            pkg_children.append({
                "name": file_name,
                "path": str(file_path),
                "type": "file",
                "size": len(content)
            })
        
        nm_children.append({
            "name": pkg,
            "path": str(pkg_path),
            "type": "directory",
            "children": pkg_children
        })
    
    for child in structure["children"]:
        if child["name"] == "node_modules":
            child["children"] = nm_children
            break
    
    # .git directory (should be excluded)
    git_path = base_path / ".git"
    git_path.mkdir(parents=True, exist_ok=True)
    
    git_files = [
        ("config", "[core]\n\trepositoryformatversion = 0\n"),
        ("HEAD", "ref: refs/heads/main\n")
    ]
    
    git_children = []
    for file_name, content in git_files:
        file_path = git_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        git_children.append({
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    # .git/objects directory
    objects_path = git_path / "objects"
    objects_path.mkdir(parents=True, exist_ok=True)
    git_children.append({
        "name": "objects",
        "path": str(objects_path),
        "type": "directory",
        "children": []
    })
    
    for child in structure["children"]:
        if child["name"] == ".git":
            child["children"] = git_children
            break
    
    # assets directory
    assets_path = base_path / "assets"
    assets_children = []
    
    # assets/css
    css_path = assets_path / "css"
    css_path.mkdir(parents=True, exist_ok=True)
    
    css_files = [
        ("main.css", "body { margin: 0; }\n"),
        ("responsive.css", "@media (max-width: 768px) { }\n")
    ]
    
    css_children = []
    for file_name, content in css_files:
        file_path = css_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        css_children.append({
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    assets_children.append({
        "name": "css",
        "path": str(css_path),
        "type": "directory",
        "children": css_children
    })
    
    # assets/js
    js_path = assets_path / "js"
    js_path.mkdir(parents=True, exist_ok=True)
    
    js_files = [
        ("app.js", "console.log('Hello');\n"),
        ("utils.js", "function formatDate(d) { return d; }\n")
    ]
    
    js_children = []
    for file_name, content in js_files:
        file_path = js_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        js_children.append({
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    assets_children.append({
        "name": "js",
        "path": str(js_path),
        "type": "directory",
        "children": js_children
    })
    
    for child in structure["children"]:
        if child["name"] == "assets":
            child["children"] = assets_children
            break
    
    # config directory
    config_path = base_path / "config"
    config_children = []
    
    config_files = [
        ("development.yaml", "debug: true\n"),
        ("production.yaml", "debug: false\n"),
        ("staging.yaml", "debug: false\n")
    ]
    
    for file_name, content in config_files:
        file_path = config_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        config_children.append({
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    for child in structure["children"]:
        if child["name"] == "config":
            child["children"] = config_children
            break
    
    # logs directory with log files
    logs_path = base_path / "logs"
    logs_children = []
    
    logs_files = [
        ("app.log", "INFO: Application started\n"),
        ("error.log", "ERROR: Something went wrong\n"),
        ("debug.log", "DEBUG: Variable value = 42\n"),
        ("access.log.1", "127.0.0.1 - - [01/Jan/2024:00:00:00]\n")
    ]
    
    for file_name, content in logs_files:
        file_path = logs_path / file_name
        file_path.write_text(content, encoding='utf-8')
        
        logs_children.append({
            "name": file_name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    for child in structure["children"]:
        if child["name"] == "logs":
            child["children"] = logs_children
            break
    
    # Add some files with different extensions for pattern testing
    extra_files = [
        (base_path / "temp.bak", "backup content"),
        (base_path / "data.tmp", "temporary data"),
        (base_path / "cache.json", '{"cached": true}'),
        (base_path / "output.log", "Log entry")
    ]
    
    for file_path, content in extra_files:
        file_path.write_text(content, encoding='utf-8')
        
        structure["children"].append({
            "name": file_path.name,
            "path": str(file_path),
            "type": "file",
            "size": len(content)
        })
    
    return structure


def main():
    """Create the test structure and save the expected structure to JSON."""
    import json
    
    base_dir = Path(__file__).parent / "test_structure"
    base_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Creating test structure in: {base_dir}")
    structure = create_test_structure(base_dir)
    
    # Save expected structure for verification
    structure_file = Path(__file__).parent / "expected_structure.json"
    with open(structure_file, 'w', encoding='utf-8') as f:
        json.dump(structure, f, indent=2, ensure_ascii=False)
    
    print(f"Expected structure saved to: {structure_file}")
    print("Test structure creation complete.")


if __name__ == "__main__":
    main()
