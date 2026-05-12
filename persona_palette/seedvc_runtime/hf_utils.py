import os
from pathlib import Path
from huggingface_hub import hf_hub_download


def _local_repo_candidates(local_root, repo_id):
    owner, _, repo = repo_id.partition("/")
    hf_root = Path(local_root) / "hf"
    candidates = [
        hf_root / repo_id.replace("/", "--"),
        hf_root / repo,
    ]
    if owner:
        candidates.append(hf_root / owner / repo)
    return candidates


def load_custom_model_from_hf(repo_id, model_filename="pytorch_model.bin", config_filename=None):
    local_root = os.environ.get("PERSONAPALETTE_SEEDVC_MODEL_DIR")
    if local_root:
        for repo_dir in _local_repo_candidates(local_root, repo_id):
            local_model = repo_dir / model_filename
            if local_model.is_file():
                if config_filename is None:
                    return str(local_model)
                local_config = repo_dir / config_filename
                if local_config.is_file():
                    return str(local_model), str(local_config)

    os.makedirs("./checkpoints", exist_ok=True)
    model_path = hf_hub_download(repo_id=repo_id, filename=model_filename, cache_dir="./checkpoints")
    if config_filename is None:
        return model_path
    config_path = hf_hub_download(repo_id=repo_id, filename=config_filename, cache_dir="./checkpoints")

    return model_path, config_path
