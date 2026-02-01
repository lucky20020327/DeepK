import os
import sys
import tempfile
import multiprocessing
import io

def _safe_execute(code_str, input_str, tmp_path, return_list):
    sorted_executed_lines = []
    executed_lines = {}

    def tracer(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == tmp_path:
            lineno = frame.f_lineno
            with open(tmp_path, "r") as f:
                lines = f.readlines()
                line = lines[lineno - 1].strip("\n")
                if lineno not in executed_lines:
                    executed_lines[lineno] = line
        return tracer

    sys.stdin = io.StringIO(input_str)
    compiled_code = compile(code_str, tmp_path, "exec")
    sys.settrace(tracer)
    try:
        exec(compiled_code, {'__name__': '__main__'})
        sorted_keys = sorted(executed_lines.keys())
        for key in sorted_keys:
            sorted_executed_lines.append(executed_lines[key])
    except Exception as e:
        sorted_keys = sorted(executed_lines.keys())
        for key in sorted_keys:
            sorted_executed_lines.append(executed_lines[key])
        sorted_executed_lines.append(f"[Error]: {e}")
    finally:
        sys.settrace(None)
        return_list.extend(sorted_executed_lines)
        os.unlink(tmp_path)


def get_executed_lines(code_str, input_str, timeout=10):
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".py") as tmp_file:
        tmp_file.write(code_str)
        tmp_path = tmp_file.name

    manager = multiprocessing.Manager()
    return_list = manager.list()

    p = multiprocessing.Process(
        target=_safe_execute, args=(code_str, input_str, tmp_path, return_list)
    )
    p.start()
    p.join(timeout)

    if p.is_alive():
        p.terminate()
        return_list.append(f"[Timeout > {timeout}s]")

    return list(return_list)