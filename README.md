# Dataset

用于 `Drivor-Steervit-new-data-noregister` 的 Stage-3 实例文本、逐句 grounding 标签、训练与评测 PDM metric cache，以及当前完成全量 NAVTEST 评测后分数最高的 epoch21 权重。

## 内容

| 数据划分 | 场景数 | 文件 |
| --- | ---: | --- |
| train | 85,109 | `data/stage3_train.tar.gz` |
| val | 18,179 | `data/stage3_val.tar.gz` |
| test | 12,146 | `data/stage3_test.tar.gz` |

每个压缩包包含对应划分的 `dataset_index.jsonl`、该索引引用的全部 grounding `.npz`、`COMPLETE.json` 和 `summary.json`。NPZ 内容保持原样；索引中的机器绝对路径改为可迁移的相对路径。数据生成时的审计文件、中间结果和运行日志未放入压缩包。

大文件由 Git LFS 管理。文件大小、SHA-256、源路径和源代码提交记录在 `metadata/data_manifest.json`，校验列表为 `SHA256SUMS`。

## 下载和解包

需要本机 Git、Git LFS、Python 3.10 或更新版本：

```bash
git lfs install
git clone https://github.com/John122-art/Dataset.git
cd Dataset
git lfs pull
sha256sum -c SHA256SUMS

# NAVSIM_ROOT 是已经准备好的原始 NAVSIM 数据根目录。
python scripts/unpack_dataset.py --navsim-root /path/to/navsim/dataset
```

解包结果位于 `data/stage3_instance_full/`。脚本会检查压缩包 SHA-256、场景数和标签文件是否齐全，然后将标签与图像路径改为本机路径。为避免覆盖已有数据，脚本会拒绝向已存在的 `data/stage3_instance_full/` 解包。

原始 NAVSIM 图像、日志和地图需要单独准备。训练与评测的 PDM metric cache 已另行提供，见下一节。原始数据来源：[OpenScene](https://huggingface.co/datasets/OpenDriveLab/OpenScene)，数据组织与下载说明见 [NAVSIM](https://github.com/autonomousvision/navsim)。需要的目录结构如下：

```text
NAVSIM_ROOT/
├── maps/
├── navsim_logs/
│   ├── trainval/
│   └── test/
└── sensor_blobs/
    ├── trainval/
    └── test/
```

在原训练代码中，将 `STAGE3_BUNDLE` 指向解包后的目录；`OPENSCENE_DATA_ROOT` 指向上述原始数据根目录：

```bash
export STAGE3_BUNDLE="/path/to/Dataset/data/stage3_instance_full"
export OPENSCENE_DATA_ROOT="/path/to/navsim/dataset"
export NUPLAN_MAPS_ROOT="$OPENSCENE_DATA_ROOT/maps"
```

## PDM metric cache

| 缓存 | 场景数 | 用途 |
| --- | ---: | --- |
| `navtrain` | 103,288 | 训练和验证，与 Stage-3 train + val 的 token 完全对应 |
| `navtest` | 12,146 | 全量 NAVTEST PDMS 评测 |

缓存文件保留原始 `metric_cache.pkl` 字节，文件本身已采用 LZMA 压缩。为方便下载和重试，缓存打包为每个不超过 512 MiB 的独立 TAR 分片，使用 Git LFS 存储，无需手动拼接。路径、大小、场景数、每片 SHA-256 见 `metadata/pdm_metric_cache_manifest.json`；逐个缓存文件的校验记录见 `metadata/pdm_navtrain_files.jsonl.gz` 和 `metadata/pdm_navtest_files.jsonl.gz`。

```bash
# 在仓库目录执行；可单独获取缓存分片。
git lfs pull --include="data/pdm_metric_cache_*.tar"

# 校验分片与每个缓存文件，并将 metadata CSV 的路径改成本机绝对路径。
python scripts/unpack_pdm_cache.py

# 也可以仅解包一个划分，或指定缓存存放位置。
python scripts/unpack_pdm_cache.py --split navtest --destination /path/to/pdm_cache
```

默认解包到 `data/pdm_metric_cache/navtrain/` 和 `data/pdm_metric_cache/navtest/`。指定 `--destination` 时，这两个划分放在指定目录下。脚本拒绝覆盖已经存在的缓存目录。

训练启动脚本使用：

```bash
export DRIVOR_TRAIN_METRIC_CACHE_PATH="/path/to/Dataset/data/pdm_metric_cache/navtrain"
```

`run_scratch_8gpu_dlc.sh` 会在尚不存在时创建 `$NAVSIM_EXP_ROOT/train_metric_cache` 软链接。已有工程需要确认该软链接指向解包后的训练缓存。评测时，将 `evaluate_drivor_steer.py` 的 `--metric-cache` 设置为 `/path/to/Dataset/data/pdm_metric_cache/navtest`。

## Checkpoint 和评测

```text
checkpoints/langinst_noreg_h8_16gpu_40ep/12.07_10.33/
├── code/hydra/config.yaml
└── lightning_logs/version_0/checkpoints/epoch=21-step=8866.ckpt
```

权重保留原始 Lightning checkpoint 格式与目录层次；保存的 Hydra 配置保留原训练参数。迁移机器时，需要按实际位置调整配置中的 DINOv2、RoBERTa、SteerViT 等本地模型路径，并准备原代码要求的模型依赖。

| 项目 | 值 |
| --- | --- |
| epoch / global step | 21 / 8866 |
| 完整 NAVTEST 场景数 | 12,146 |
| 成功 / 失败 | 12,146 / 0 |
| 最终 PDMS | **93.9153092293** |
| 精度 | FP32 |
| 语言输入 | `correct`，每个相机第一个 Stage-3 句子 |
| 续评 batch size | 12；前 4,720 个场景使用 16，续评前轨迹一致性校验通过 |

原始评测汇总和配置来源见 `metadata/epoch21_summary.json` 与 `metadata/epoch21_provenance.json`。这里的分数是完整 NAVTEST 结果。
