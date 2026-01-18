#!/usr/bin/env python3
"""
AI Repo Tool - Entry Point
==========================

Quick start script for running the application.

Usage:
    python run.py [command]

Commands:
    serve       Start the API server only (default)
    dev         Start both frontend and backend for development
    build       Build the frontend for production
    start       Build frontend and start the full application
    test        Run tests
    stop        Stop any running backend server

Examples:
    python run.py start         # Build frontend + start server (hackathon demo)
    python run.py dev           # Development mode with hot reload
    python run.py serve         # API server only
    python run.py build         # Build frontend only
    python run.py stop          # Stop existing backend server
"""

import sys
import os
import asyncio
import subprocess
import socket
import signal
import time
import webbrowser
import threading
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))


def print_banner():
    """Print welcome banner."""
    banner = """
    +-----------------------------------------------------------+
    |                                                           |
    |     AI Repo Tool - Your AI Staff Engineer                 |
    |                                                           |
    |     Analyze repos - Answer questions - Plan refactors     |
    |                                                           |
    +-----------------------------------------------------------+
    """
    print(banner)


def check_environment():
    """Check required environment variables."""
    from dotenv import load_dotenv
    load_dotenv()
    
    # Check for Gemini API key (primary) or fallback to LLM_API_KEY
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")
    
    if not api_key:
        print("[ERROR] Missing required environment variable: GEMINI_API_KEY")
        print("\nCreate a .env file with your Gemini API key:")
        print("   GEMINI_API_KEY=your-api-key-here")
        print("\n   Get your API key from: https://aistudio.google.com/")
        sys.exit(1)
    
    # Also set LLM_API_KEY for config.py to pick up
    if not os.environ.get("LLM_API_KEY"):
        os.environ["LLM_API_KEY"] = api_key
    
    print("[OK] Environment configured (using Gemini)")


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Check if a port is already in use."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return False
        except OSError:
            return True


def kill_process_on_port(port: int, wait_for_release: bool = True) -> bool:
    """
    Kill any process using the specified port (Windows only).

    Args:
        port: Port number to free
        wait_for_release: If True, wait up to 10 seconds for port to be released

    Returns:
        True if port was freed successfully, False otherwise
    """
    if sys.platform != "win32":
        # Linux/macOS support
        try:
            # Method 1: Use fuser
            subprocess.run(["fuser", "-k", f"{port}/tcp"], capture_output=True)
            
            # Method 2: Use lsof
            result = subprocess.run(["lsof", "-ti", f":{port}"], capture_output=True, text=True)
            if result.stdout.strip():
                pids = result.stdout.strip().split()
                for pid in pids:
                    try:
                        os.kill(int(pid), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            
            if not wait_for_release:
                return True
                
            # Wait for release
            for _ in range(10):
                if not is_port_in_use(port):
                    return True
                time.sleep(0.5)
            return not is_port_in_use(port)
        except Exception as e:
            print(f"[WARN] Linux port cleanup failed: {e}")
            return False

    try:
        # Method 1: Use netstat to find PIDs
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            timeout=10
        )

        pids_to_kill = set()
        for line in result.stdout.split("\n"):
            if f":{port}" in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    try:
                        pid = int(parts[-1])
                        # Don't kill current process
                        if pid > 0 and pid != os.getpid():
                            pids_to_kill.add(pid)
                    except (ValueError, IndexError):
                        pass

        # Method 2: Use PowerShell Get-NetTCPConnection as fallback
        if not pids_to_kill:
            try:
                ps_cmd = f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess"
                result = subprocess.run(
                    ["powershell", "-Command", ps_cmd],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                for line in result.stdout.strip().split("\n"):
                    try:
                        pid = int(line.strip())
                        if pid > 0 and pid != os.getpid():
                            pids_to_kill.add(pid)
                    except (ValueError, AttributeError):
                        pass
            except Exception:
                pass

        if not pids_to_kill:
            # Port might be in TIME_WAIT state (zombie socket)
            # Check if we can actually bind to it
            test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                test_sock.bind(('0.0.0.0', port))
                test_sock.close()
                # Port is actually free, just a zombie entry
                print(f"   Port {port} appears free (zombie netstat entry)")
                return True
            except OSError:
                # Port really is in use but we can't find the process
                print(f"   Could not find process using port {port}")
                return False

        # Kill each process using taskkill /F /T (force + kill process tree)
        killed_any = False
        for pid in pids_to_kill:
            try:
                # Force kill the entire process tree immediately
                # Don't try graceful first - it often fails with uvicorn subprocesses
                result = subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    timeout=5,
                    text=True
                )

                if result.returncode == 0:
                    print(f"   Terminated process {pid} and its children")
                    killed_any = True
                else:
                    # Process might already be dead
                    print(f"   Process {pid} already terminated or not found")

            except subprocess.TimeoutExpired:
                print(f"   Warning: Timeout killing PID {pid}")
            except Exception as e:
                print(f"   Warning: Could not kill PID {pid}: {e}")

        if not killed_any:
            return False

        # Wait for port to be released (Windows can take time to release sockets)
        if wait_for_release:
            print("   Waiting for Windows to release the socket...")
            for i in range(30):  # Wait up to 15 seconds (30 * 0.5s)
                time.sleep(0.5)

                # Try to bind to the port
                test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                test_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    test_sock.bind(('0.0.0.0', port))
                    test_sock.close()
                    print(f"   Port {port} is now free")
                    return True
                except OSError:
                    test_sock.close()
                    continue

            # Port still in use after waiting
            print(f"   Warning: Port {port} still in use after 15 seconds")
            print(f"   This may be a Windows TIME_WAIT state - try again in 30 seconds")
            return False

        return True

    except Exception as e:
        print(f"[WARN] Could not kill process: {e}")
        return False


def check_node():
    """Check if Node.js is installed."""
    try:
        result = subprocess.run(["node", "--version"], capture_output=True, text=True)
        if result.returncode == 0:
            print(f"[OK] Node.js {result.stdout.strip()}")
            return True
    except FileNotFoundError:
        pass
    
    print("[WARN] Node.js not found - frontend features unavailable")
    return False


def build_frontend():
    """Build the frontend for production."""
    frontend_dir = PROJECT_ROOT / "frontend"
    
    if not frontend_dir.exists():
        print("[ERROR] Frontend directory not found")
        return False
    
    print("Building frontend...")
    
    # Install dependencies if needed
    node_modules = frontend_dir / "node_modules"
    if not node_modules.exists():
        print("   Installing dependencies...")
        result = subprocess.run(
            ["npm", "install"],
            cwd=frontend_dir,
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(f"[ERROR] npm install failed: {result.stderr}")
            return False
    
    # Build the frontend
    print("   Running npm build...")
    result = subprocess.run(
        ["npm", "run", "build"],
        cwd=frontend_dir,
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print(f"[ERROR] Build failed: {result.stderr}")
        return False
    
    dist_dir = frontend_dir / "dist"
    if dist_dir.exists():
        print("[OK] Frontend built successfully")
        return True
    
    print("[ERROR] Build completed but dist folder not found")
    return False


def serve():
    """Start the API server with proper cleanup on exit."""
    import uvicorn
    import atexit

    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "8000"))

    # PID file for tracking running server
    pid_file = PROJECT_ROOT / ".server.pid"

    # Check if port is already in use
    if is_port_in_use(port):
        print(f"\n[WARN] Port {port} is already in use!")

        # Auto-kill by default (set AUTO_KILL_PORT=0 to disable)
        auto_kill = os.environ.get("AUTO_KILL_PORT", "1").lower() not in ("0", "false", "no")

        if auto_kill:
            print("   Auto-killing existing process...")
            if not kill_process_on_port(port, wait_for_release=True):
                print("[ERROR] Could not clear port. Please stop the process manually:")
                print(f"   Run: python run.py stop")
                sys.exit(1)

            # Double-check port is free
            if is_port_in_use(port):
                print("[ERROR] Port still in use after cleanup.")
                print(f"   Manual cleanup: netstat -ano | findstr :{port}")
                sys.exit(1)

            print(f"[OK] Port {port} is now available")
        else:
            print("   Auto-kill disabled (AUTO_KILL_PORT=0)")
            print("   Options:")
            print(f"   1. Run 'python run.py stop' to kill existing server")
            print(f"   2. Set a different port: API_PORT=8001 python run.py serve")
            sys.exit(1)

    # Write PID file
    try:
        pid_file.write_text(str(os.getpid()))
    except Exception:
        pass

    # Cleanup PID file on exit
    def cleanup_pid():
        try:
            pid_file.unlink(missing_ok=True)
        except Exception:
            pass

    atexit.register(cleanup_pid)

    # Register signal handlers for clean shutdown on Windows
    def signal_handler(signum, frame):
        print("\n[INFO] Shutting down server...")
        cleanup_pid()
        sys.exit(0)

    # Windows uses SIGBREAK for Ctrl+Break
    if sys.platform == "win32":
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)
        if hasattr(signal, 'SIGBREAK'):
            signal.signal(signal.SIGBREAK, signal_handler)

    # Check if frontend is built
    frontend_dist = PROJECT_ROOT / "frontend" / "dist"
    if frontend_dist.exists():
        print(f"Frontend available at: http://localhost:{port}")
    else:
        print("Tip: Run 'python run.py start' to include the frontend")

    print(f"Starting server at http://localhost:{port}")
    print(f"API docs: http://localhost:{port}/docs")
    print("   Press Ctrl+C to stop\n")

    # IMPORTANT: Disable reload by default to prevent zombie subprocess
    # Reload mode creates a parent+child process, and the child often survives
    # Only enable reload if explicitly requested via DEV_RELOAD=1
    use_reload = os.environ.get("DEV_RELOAD", "").lower() in ("1", "true")

    if use_reload:
        print("[WARN] Reload mode enabled - may leave zombie processes on Windows")
        print("   Use 'python run.py stop' if port gets stuck\n")

    # Open browser after a short delay
    def open_browser():
        time.sleep(2)
        url = f"http://localhost:{port}"
        try:
            # Check for DISPLAY on Linux to avoid xdg-open noise in headless envs
            if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
                return
                
            # Check if we have any browser available
            webbrowser.get()
            print(f"[INFO] Opening browser to {url}")
            webbrowser.open(url)
        except (webbrowser.Error, Exception):
            # Silently fail if no browser is found or errors occur
            pass

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        uvicorn.run(
            "api.main:app",
            host=host,
            port=port,
            reload=use_reload,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n[INFO] Server stopped by user")
    finally:
        cleanup_pid()
        # Give OS time to release the socket
        time.sleep(0.5)


def start():
    """Build frontend and start the full application."""
    if check_node():
        if not build_frontend():
            print("\n[WARN] Continuing without frontend...")
    
    serve()


def dev():
    """
    Start development mode with both frontend and backend.

    WARNING: Dev mode uses reload=True which can leave zombie processes on Windows.
    If you encounter port issues, run: python run.py stop
    """
    # import threading # Moved to top-level

    print("Starting development mode...\n")

    port = int(os.environ.get("API_PORT", "8000"))

    # Check if port is already in use
    if is_port_in_use(port):
        print(f"[WARN] Port {port} is already in use!")
        print(f"   Killing existing process...")
        if not kill_process_on_port(port, wait_for_release=True):
            print("[ERROR] Could not clear port. Please stop the process manually:")
            print(f"   python run.py stop")
            sys.exit(1)

        # Verify port is actually free
        if is_port_in_use(port):
            print(f"[ERROR] Port {port} still in use after cleanup")
            sys.exit(1)

        print(f"[OK] Port {port} is now available")

    # Use a subprocess instead of thread for better process control
    backend_proc = None

    def start_backend_subprocess():
        """Start backend in a subprocess for proper signal handling."""
        nonlocal backend_proc
        
        # Write PID file for cleanup
        pid_file = PROJECT_ROOT / ".server.pid"
        
        # Use subprocess.Popen instead of uvicorn.run() to avoid signal issues
        backend_proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn",
                "api.main:app",
                "--host", "0.0.0.0",
                "--port", str(port),
                "--reload"
            ],
            cwd=PROJECT_ROOT
        )
        
        pid_file.write_text(str(backend_proc.pid))
        return backend_proc

    # Start backend as subprocess (not thread)
    backend_proc = start_backend_subprocess()

    # Start frontend dev server as a subprocess as well
    frontend_proc = None
    frontend_dir = PROJECT_ROOT / "frontend"
    if frontend_dir.exists() and check_node():
        print("Starting frontend dev server...")
        frontend_proc = subprocess.Popen(
            ["npm", "run", "dev"],
            cwd=frontend_dir,
            stdout=subprocess.DEVNULL, # Suppress noisy npm output
            stderr=subprocess.DEVNULL
        )
        print("   Frontend will be at: http://localhost:5173\n")
    
    # Open browser once everything is starting up
    def open_dev_browser():
        time.sleep(5) # Greater delay for frontend to be ready
        try:
            # Check for DISPLAY on Linux
            if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
                return

            webbrowser.get()
            print("[INFO] Opening browser to http://localhost:5173")
            webbrowser.open("http://localhost:5173")
        except (webbrowser.Error, Exception):
            pass
    
    threading.Thread(target=open_dev_browser, daemon=True).start()

    print("   Press Ctrl+C to stop both servers\n")
    
    try:
        # Keep main thread alive and monitor processes
        while True:
            if backend_proc.poll() is not None:
                print("[ERROR] Backend process exited unexpectedly")
                break
            if frontend_proc and frontend_proc.poll() is not None:
                print("[ERROR] Frontend process exited unexpectedly")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[INFO] Shutting down dev servers...")
    finally:
        if backend_proc:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
        
        if frontend_proc:
            frontend_proc.terminate()
            try:
                frontend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                frontend_proc.kill()
        
        cleanup_dev_mode(port)


def cleanup_dev_mode(port: int):
    """Clean up dev mode processes."""
    print("   Cleaning up processes...")

    # Kill any process on the port
    if is_port_in_use(port):
        kill_process_on_port(port, wait_for_release=True)

    # Remove PID file
    pid_file = PROJECT_ROOT / ".server.pid"
    pid_file.unlink(missing_ok=True)

    print("[OK] Dev mode stopped")


def stop():
    """Stop any running backend server and free port 8000."""
    port = int(os.environ.get("API_PORT", "8000"))
    pid_file = PROJECT_ROOT / ".server.pid"

    print(f"Stopping backend server on port {port}...")

    # Try PID file first
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text().strip())
            print(f"   Found PID file with process {pid}")

            if sys.platform == "win32":
                # Kill process tree on Windows to catch uvicorn reload subprocesses
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    timeout=5
                )
            else:
                # Unix-like system
                os.kill(pid, signal.SIGTERM)

            pid_file.unlink(missing_ok=True)
            print(f"   Killed process {pid}")
        except Exception as e:
            print(f"   Could not kill PID from file: {e}")

    # Kill any process on the port (catches orphaned processes)
    if is_port_in_use(port):
        print(f"   Found process on port {port}")
        if not kill_process_on_port(port, wait_for_release=True):
            print(f"[ERROR] Could not free port {port}")
            print(f"   Manual cleanup: netstat -ano | findstr :{port}")
            sys.exit(1)

    # Final verification
    if is_port_in_use(port):
        print(f"[ERROR] Port {port} still in use after cleanup")
        print(f"   Run: netstat -ano | findstr :{port}")
        print(f"   Then: taskkill /F /T /PID <pid>")
        sys.exit(1)

    print(f"[OK] Server stopped, port {port} is free")


def run_tests():
    """Run the comprehensive test suite."""
    print("Running tests...\n")
    # Run our custom multi-owner test runner
    test_script = PROJECT_ROOT / "tests" / "run_all_tests.py"
    result = subprocess.run(
        [sys.executable, str(test_script)],
        cwd=PROJECT_ROOT
    )
    sys.exit(result.returncode)


def show_help():
    """Show help message."""
    print(__doc__)


def main():
    """Main entry point."""
    print_banner()
    
    # Parse command
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    
    if command in ["-h", "--help", "help"]:
        show_help()
        return
    
    if command == "test":
        run_tests()
        return
    
    if command == "build":
        if check_node():
            build_frontend()
        return
    
    if command == "stop":
        stop()
        return
    
    # Check environment for commands that need API
    check_environment()
    
    if command == "serve":
        serve()
    elif command == "start":
        start()
    elif command == "dev":
        dev()
    else:
        print(f"[ERROR] Unknown command: {command}")
        show_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
