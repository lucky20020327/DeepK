python debug_knowledge_generator.py \
    --file_to_think train_hard \
    --language python \
    --model deepseek \
    --api_key $deepseek_key \
    --dataset_base_path $project_path/dataset/train\
    --result_base_path $project_path/result/train \
    --logfile_base_path $project_path/logs/train \
    --with_bug_understanding True \
    --with_actions True