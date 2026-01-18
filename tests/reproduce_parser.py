
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingestion.parser import _find_block_end

def test_find_block_robustness():
    print("TEST: Verifying parser robustness...")
    
    # Case 1: Normal block
    lines = ["function {", "  code;", "}"]
    end = _find_block_end(lines, 0)
    assert end == 3, f"Expected 3, got {end}"
    print("  ✓ Normal block ok")
    
    # Case 2: Unbalanced braces (forever open)
    # Should match fallback behavior (start_idx + 1)
    lines = ["function {"] * 10
    end = _find_block_end(lines, 0)
    assert end == 1, f"Expected 1 (fallback), got {end}"
    print("  ✓ EOF safety check ok")
    
    # Case 3: Empty lines
    lines = []
    end = _find_block_end(lines, 0)
    assert end == 0, f"Expected 0, got {end}"
    print("  ✓ Empty input safety check ok")
    
    print("✅ SUCCESS: Parser helper is robustness.")

if __name__ == "__main__":
    test_find_block_robustness()
