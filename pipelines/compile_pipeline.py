"""
Compile the product analysis pipeline to a JSON template.

Usage:
    python pipelines/compile_pipeline.py

Output:
    product_pipeline.json  (in the project root)
"""

import os
import sys

from kfp import compiler

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from product_pipeline import product_analysis_pipeline


def main() -> None:
    """Compile the pipeline and write the template JSON."""
    output_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "product_pipeline.json",
    )

    print(f"Compiling pipeline to: {output_path}")
    compiler.Compiler().compile(
        pipeline_func=product_analysis_pipeline,
        package_path=output_path,
    )
    print(f"[OK] Pipeline compiled successfully: {output_path}")


if __name__ == "__main__":
    main()
