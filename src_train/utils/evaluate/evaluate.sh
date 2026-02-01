python evaluate_rag.py \
    --result_file test_result_no_bug_type_cot_6cluster_6example_random \
    --model llama8b \
    --dataset acpr \
    --test_file test \
    --dataset_base_path $project_path/dataset \
    --result_base_path $project_path/result \
    --logfile_base_path $project_path/logs \
