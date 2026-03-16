"""
JGP Protocol - Setup Configuration
"""
from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="jgp-protocol",
    version="1.0.0",
    author="JGP Protocol Contributors",
    author_email="2569884157@qq.com",
    description="A hierarchical governance protocol with multi-tier consensus and constitutional constraints",
    long_description=long_description,
    url="https://github.com/yourusername/simple_jgp",
    license="MIT",
    packages=find_packages(where="src"),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    python_requires=">=3.8",
    install_requires=[
        # No external dependencies required
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "coverage>=5.0.0",
        ],
    },
)
