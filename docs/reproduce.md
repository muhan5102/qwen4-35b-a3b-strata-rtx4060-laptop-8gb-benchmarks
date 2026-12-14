# 复现指南

已核对环境：Windows、RTX 4060 Laptop 8 GB、32 GB RAM，Strata Desktop 0.2.30 / NVIDIA q4-lite 0.1.79（CUDA 13.0）。下面的命令从仓库根目录运行，生成独立配置，不覆盖 Desktop 的设置。

## 1. 下载对应版本

- 从 [Strata 0.2.30 发布页](https://github.com/Niko1221/Strata/releases/tag/v0.2.30) 下载并分别解压 Windows 的 `strata-control-0.1.79-windows-x86_64.zip` 和 `strata-q4-lite-0.1.79-windows-x86_64-cuda-cuda13.tar.gz`。保留各自捆绑的依赖文件。后面的配置工具会用校验清单核对该版 Windows CUDA 13 的 strata.exe，旧引擎无法通过校验。
- 准备 Hugging Face 的 `hf` 命令和可用的 NVIDIA 驱动。建议在空间充足的磁盘上操作，分片之外还要存放预处理产物。
- 权重版本以[校验清单](../profiles/windows-assets.json)为准。Q2 的第一分片后来更新过，不用最新版替换下面锁定的版本。

```powershell
$Control = 'X:\strata-control'                    # 含 strata.py
$Engine  = 'X:\strata-q4-lite\strata.exe'           # 按实际解压位置修改
$Base    = 'X:\qwen4-128k'
$Py = Join-Path $Control 'python\python.exe'
$Model = 'iq4'                                     # 或 'q2'
$Meta = Get-Content profiles/windows-assets.json -Raw | ConvertFrom-Json
$Spec = $Meta.models.PSObject.Properties[$Model].Value
$Tier = $Spec.tier
$Download = Join-Path $Base $Model
$Prepared = Join-Path $Download 'prepared'
$Files = 1..2 | ForEach-Object { 'Qwen4-35B-A3B-abliterated-{0}-{1:00000}-of-00002.gguf' -f $Tier, $_ }

hf download $Meta.source "$Tier/$($Files[0])" "$Tier/$($Files[1])" --revision $Meta.revision --local-dir $Download
if ($LASTEXITCODE -ne 0) { throw '模型下载失败' }

$Shards = Join-Path $Download $Tier
for ($i = 0; $i -lt 2; $i++) {
    $File = Join-Path $Shards $Files[$i]
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash -ne $Spec.shards[$i].sha256) {
        throw "权重校验失败：$($Files[$i])"
    }
}
$Shard1 = Join-Path $Shards $Files[0]
New-Item -ItemType Directory -Force $Prepared | Out-Null
```

## 2. 准备引擎文件

使用 Control 随附的工具。第二分片原样保留，供引擎加载 PLE；词表从第一分片导出，不用另一个版本的 tokenizer 替换。

```powershell
$Trunk = Join-Path $Prepared 'trunk40.gguf'
$Pack  = Join-Path $Prepared 'pack'
$Mtp   = Join-Path $Prepared 'mtp'
$Rank  = Join-Path $Prepared 'expert-profile-40x256.bin'

& $Py "$Control\tools\qwen4_split_gguf.py" --gguf $Shard1 --out $Trunk
if ($LASTEXITCODE -ne 0) { throw 'trunk 导出失败' }
& $Py "$Control\tools\iq_pack.py" --gguf $Trunk --out $Pack --compat-bf16
if ($LASTEXITCODE -ne 0) { throw 'pack 生成失败' }
& $Py "$Control\tools\strata_tokenizer.py" --gguf $Shard1 --out $Prepared
if ($LASTEXITCODE -ne 0) { throw 'tokenizer 导出失败' }
Push-Location $Control
try {
    & $Py -c 'import sys; from pathlib import Path; from strata_control.qwen4_family import write_uniform_profile; write_uniform_profile(Path(sys.argv[1]))' $Rank
    if ($LASTEXITCODE -ne 0) { throw '专家描述生成失败' }
} finally {
    Pop-Location
}
```

**IQ4：**从锁定的第一分片导出同档 MTP。已核对生成的文件与实测使用的草稿一致。

```powershell
& $Py "$Control\tools\qwen4_mtp_rt.py" --gguf $Shard1 --out $Mtp --experts iq4_nl
if ($LASTEXITCODE -ne 0) { throw 'MTP 导出失败' }
```

**Q2：**先把 [SC117 的 MTP 补丁](https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-UD-GGUF/tree/4506910f25535c114bb2139213518677e6c1335e/mtp_patch)应用到原第一分片的副本，再用 `--experts native` 导出。已在 Windows 用 Control 0.1.79 验证，生成的 4 个草稿文件与实测版 SHA-256 全部一致。副本只用于提取草稿，主模型仍使用前面锁定的原分片；不要使用 `--in-place`。副本额外需要约 15.1 GiB，草稿校验成功后可移除该副本。

```powershell
$PatchMeta = $Spec.mtp_patch
hf download $Meta.source $PatchMeta.file $PatchMeta.applier --revision $PatchMeta.revision --local-dir $Download
if ($LASTEXITCODE -ne 0) { throw 'MTP 补丁下载失败' }

$Patch = Join-Path $Download $PatchMeta.file
$Applier = Join-Path $Download $PatchMeta.applier
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Patch).Hash -ne $PatchMeta.sha256 -or
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Applier).Hash -ne $PatchMeta.applier_sha256) {
    throw 'MTP 补丁或工具校验失败'
}
$Patched = Join-Path $Prepared 'q2-mtp-patched-shard1.gguf'
& $Py $Applier --src $Shard1 --patch $Patch --dst $Patched
if ($LASTEXITCODE -ne 0) { throw 'MTP 补丁应用失败' }

& $Py "$Control\tools\qwen4_mtp_rt.py" --gguf $Patched --out $Mtp --experts native
if ($LASTEXITCODE -ne 0) { throw 'Q2 MTP 转换失败' }
```

## 3. 生成配置并发第一条请求

```powershell
$Config = Join-Path $Download 'serve-128k.json'
# 两档均从 prepared\mtp 加载草稿；配置工具会核对草稿文件的 SHA-256
& $Py tools/make-run-config.py $Model --shards $Shards --prepared $Prepared --engine $Engine --out $Config
if ($LASTEXITCODE -ne 0) { throw '配置生成或文件校验失败' }
& $Py "$Control\strata.py" serve --profile $Config --host 127.0.0.1 --port 8095 --offline --plan
```

两档均已用现有本机产物通过 `--plan` 检查，且启动参数与实测配置一致；未在全新 Windows 安装上端到端复跑。检查无误后，关闭占显存的其他模型，再去掉 `--plan` 启动。在另一个 PowerShell 窗口执行（Q2 改用 `qwen4-sc117-ud-q2_k_xl`）：

```powershell
$Body = @{
    model = 'qwen4-sc117-ud-iq4_xs'
    messages = @(@{role='user'; content='只回复 READY'})
    max_tokens = 16
} | ConvertTo-Json -Depth 5

$Reply = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8095/v1/chat/completions' -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($Body))
$Reply.choices[0].message.content
```

收到回复后，在引擎日志核对 **131,072 token**、**MTP 窗口 2** 和实际专家锁定量。12/13 GiB 是配置预算，不是已锁定量；未达预定锁量的轮次不要混入满锁统计。预热也不计入测速。

## 4. 对照实测

12 月 14 日的正式成绩来自 Strata Desktop 原生聊天，而非上面的兼容接口。见 [新版测速题目、合成材料与执行顺序](reproduce-desktop-speed.md)。

同一材料、同一题目、相同的思考和工具设置。分别记录首字等待、整轮生成速度、已复用 token；冷读和续问分开。长输入装得下不等于找得准，测试时在材料开头、中部和末尾放置能逐项核对的值。

[完整报告](desktop-128k-report.html) · [数据口径](benchmark-data.md) · [旧报告](report.html) · [参数取舍与排查](tradeoffs.md) · [IQ4 参数](../profiles/iq4.json) · [Q2 参数](../profiles/q2.json)
