import glob
import json
import time
import javalang
import subprocess
import re
import os
import signal


def run_d4j_test(source, testmethods, bug_id):
    bugg = False
    compile_fail = False
    timed_out = False
    entire_bugg = False
    error_string = ""

    try:
        tokens = javalang.tokenizer.tokenize(source)
        parser = javalang.parser.Parser(tokens)
        parser.parse()
    except:
        print("Syntax Error")
        return compile_fail, timed_out, bugg, entire_bugg, True, None

    for t in testmethods:
        print(t.strip())
        cmd = "defects4j test -w %s/ -t %s" % (("/tmp/" + bug_id), t.strip())
        Returncode = ""
        error_file = open("stderr.txt", "wb")
        child = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=error_file,
            bufsize=-1,
            start_new_session=True,
        )
        while_begin = time.time()
        while True:
            Flag = child.poll()
            if Flag == 0:
                Returncode = child.stdout.readlines()  # child.stdout.read()
                print(b"".join(Returncode).decode("utf-8"))
                error_file.close()
                break
            elif Flag != 0 and Flag is not None:
                compile_fail = True
                error_file.close()
                with open("stderr.txt", "rb") as f:
                    r = f.readlines()
                for line in r:
                    if re.search(":\serror:\s", line.decode("utf-8")):
                        error_string = line.decode("utf-8")
                        break
                print(error_string)
                break
            elif time.time() - while_begin > 15:
                error_file.close()
                os.killpg(os.getpgid(child.pid), signal.SIGTERM)
                timed_out = True
                break
            else:
                time.sleep(0.01)
        log = Returncode
        if len(log) > 0 and log[-1].decode("utf-8") == "Failing tests: 0\n":
            continue
        else:
            bugg = True
            break

    # Then we check if it passes all the tests, include the previously okay tests
    if not bugg:
        print(
            "So you pass the basic tests, Check if it passes all the test, include the previously passing tests"
        )
        cmd = "defects4j test -w %s/" % ("/tmp/" + bug_id)
        Returncode = ""
        child = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=-1,
            start_new_session=True,
        )
        while_begin = time.time()
        while True:
            Flag = child.poll()
            if Flag == 0:
                Returncode = child.stdout.readlines()  # child.stdout.read()
                break
            elif Flag != 0 and Flag is not None:
                bugg = True
                compile_fail = True
                break
            elif time.time() - while_begin > 180:
                os.killpg(os.getpgid(child.pid), signal.SIGTERM)
                bugg = True
                timed_out = True
                break
            else:
                time.sleep(0.01)
        log = Returncode
        if len(log) > 0 and log[-1].decode("utf-8") == "Failing tests: 0\n":
            print("success")
        else:
            entire_bugg = True

    return compile_fail, timed_out, bugg, entire_bugg, False, log


def defects4j_run_validation(
    patch: str,
    item: dict,
    file_to_store_patch: str,
    dataset_folder: str,
    log_level="ERROR",
):
    """
    Input:
        - args: the arguments for the program
        - patch: the patch content. i.e. the current version of fixed code of item
        - item: the item being fixed, useless
        - file_to_store_patch: the path to store the patch
        - dataset_folder: the folder where the dataset is located
        - log_level: the log level for the logger, default is "ERROR", currently not used
    Output:
        - True if the validation is successful, False otherwise
        - The feedback message for the validation
    """

    file = file_to_store_patch

    file_folder_path = os.path.dirname(file)
    if not os.path.exists(file_folder_path):
        os.makedirs(file_folder_path)

    try:
        with open(file, "w") as f:
            f.write(patch)
    except:
        with open(file, "w") as f:
            f.write("write error ... ")

    with open(dataset_folder + "/single_function_repair.json", "r") as f:
        bug_dict = json.load(f)

    loc_folder = dataset_folder + "/location"

    current_file = file.split("/")[-1]
    bug_id = current_file.split(".")[0]
    project = bug_id.split("-")[0]
    bug = bug_id.split("-")[1]
    start = bug_dict[bug_id]["start"]
    end = bug_dict[bug_id]["end"]
    tmp_bug_id = "test_" + bug_id

    print(current_file, bug_id)

    subprocess.run("rm -rf " + "/tmp/" + tmp_bug_id, shell=True)
    subprocess.run(
        "defects4j checkout -p %s -v %s -w %s"
        % (project, bug + "b", ("/tmp/" + tmp_bug_id)),
        shell=True,
    )
    testmethods = os.popen(
        "defects4j export -w %s -p tests.trigger" % ("/tmp/" + tmp_bug_id)
    ).readlines()
    source_dir = (
        os.popen("defects4j export -p dir.src.classes -w /tmp/" + tmp_bug_id)
        .readlines()[-1]
        .strip()
    )

    with open(loc_folder + "/{}.buggy.lines".format(bug_id), "r") as f:
        locs = f.read()

    loc = set([x.split("#")[0] for x in locs.splitlines()])  # should only be one
    loc = loc.pop()
    with open(file, "r") as f:
        patch = f.readlines()

    try:
        with open("/tmp/" + tmp_bug_id + "/" + source_dir + "/" + loc, "r") as f:
            source = f.readlines()
    except:
        with open(
            "/tmp/" + tmp_bug_id + "/" + source_dir + "/" + loc,
            "r",
            encoding="ISO-8859-1",
        ) as f:
            source = f.readlines()

    source = "\n".join(source[: start - 1] + patch + source[end:])

    try:
        with open("/tmp/" + tmp_bug_id + "/" + source_dir + "/" + loc, "w") as f:
            f.write(source)
    except:
        with open(
            "/tmp/" + tmp_bug_id + "/" + source_dir + "/" + loc,
            "w",
            encoding="ISO-8859-1",
        ) as f:
            f.write(source)

    compile_fail, timed_out, bugg, entire_bugg, syntax_error, log = run_d4j_test(
        source, testmethods, tmp_bug_id
    )

    subprocess.run("rm -rf " + "/tmp/" + tmp_bug_id, shell=True)

    if (
        not compile_fail
        and not timed_out
        and not bugg
        and not entire_bugg
        and not syntax_error
    ):
        print("{} has valid patch: {}".format(bug_id, file))
        return True, None
    else:
        compile_fail, timed_out, bugg, entire_bugg, syntax_error, log
        print("{} has invalid patch: {}".format(bug_id, file))
        if compile_fail:
            message = "Compile Fail"
        elif timed_out:
            message = "Time Out"
        elif syntax_error:
            message = "Syntex Error"
        else:
            message = "Failing test: " + log[-1].decode("utf-8")[4:-1]
        return False, message
