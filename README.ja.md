# ComfyUI-PersonaPalette
[[en](README.md) | ja]

**PersonaPaletteは、既存音声からキャラクターボイス用の参照音声を作成するComfyUIノードセットです。**

元音声を `Youth`、`Brightness`、`Energy`、`Softness`、`Composure` の5つのpersona軸で調整します。生成された音声は、Irodori-TTSなどのTTS、voice cloning、reference-based speech synthesisワークフローで使う参照音声を想定しています。

PersonaPaletteはTTSエンジンではありません。最終的な音声を仕上げるマスタリング用エフェクトでもありません。
参照音声ベースのTTSに渡す前段として、元音声のキャラクター印象をDSPで少し動かし、必要に応じてSeed-VC V2で、その声に別の音声の演技をさせるためのノードです。

参照音声は近いけれど、まだキャラクターの印象に少し届かない。そんなときに使ってください。

## サンプルワークフロー

`examples` ディレクトリには、PersonaPaletteの小さなサンプルワークフローと、入力音声、生成結果を同梱しています。

![PersonaPaletteサンプルワークフロー](examples/sample_workflow.png)

| ファイル | 内容 |
| --- | --- |
| [sample_workflow.json](examples/sample_workflow.json) | ComfyUIに読み込めるサンプルワークフロー |
| [F2_surprise_regular_33.wav](examples/F2_surprise_regular_33.wav) | サンプルワークフローで使用した入力音声 |
| [new_reference_voice_00001_.mp3](examples/new_reference_voice_00001_.mp3) | 入力音声からPersonaPaletteで生成した出力音声 |

このサンプルでは、`LoadAudio` を `PersonaPalette` に接続し、`persona_ref_audio` とDSPプレビューをMP3として保存しています。読み込んだワークフローで音声ファイルが見つからない場合は、`LoadAudio` ノードで `examples/F2_surprise_regular_33.wav` を手動で読み込んでください。設定は `Youth = 0.3`、`Brightness = 0.6`、`Energy = 0.6`、`diffusion_steps = 0` なので、Seed-VCのモデルファイルなしで実行できます。

2つの音声ファイルは、ComfyUI Registryの配布物には含まれていません。ComfyUI ManagerなどでRegistryからインストールした場合は、[GitHubのexamplesフォルダ](https://github.com/kantan-kanto/ComfyUI-PersonaPalette/tree/main/examples)からダウンロードしてください。

### サンプル音声の帰属表示

`examples/F2_surprise_regular_33.wav` は、Detai Xin、Junfeng Jiang、Shinnosuke Takamichi、Yuki Saito、Akiko Aizawa、Hiroshi Saruwatari による [JVNV corpus](https://sites.google.com/site/shinnosuketakamichi/research-topics/jvnv_corpus)、「JVNV: A Corpus of Japanese Emotional Speech with Verbal Content and Nonverbal Expressions」に含まれる音声です。JVNV corpusは [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) のもとで提供されています。

`examples/new_reference_voice_00001_.mp3` は、`F2_surprise_regular_33.wav` をPersonaPaletteで処理して生成した改変サンプルです。JVNV corpusサンプルの改変物として、[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) のもとで配布します。

## ノード一覧

現在のノードは次の3つです。

```text
PersonaPalette
Unload PersonaPalette
Irodori-TTS Ref Connector
```

`Unload PersonaPalette` はPersonaPalette実行後にキャッシュ済みモデルを明示的に解放するためのノードです。

`Irodori-TTS Ref Connector` はIrodoriTTS用のノードです。Sampler の `ref_audio_config` 入力へ接続してください。[kantan-kanto/ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS) の `IrodoriTTS-v2 Sampler` で動作確認済み。IrodoriTTS-v5 では不要です。

## PersonaPalette

### 入力

| 入力 | 型 | デフォルト | 説明 |
| --- | --- | ---: | --- |
| `audio` | AUDIO | required | 元になる声。persona軸はこの声を変える |
| `acting_audio` | AUDIO | optional | `audio` の声に演じさせる音声。`diffusion_steps` を `1` 以上にする必要がある |
| `youth` | FLOAT | `0.0` | 若い / 大人びた声。ピッチと声質が一緒に動く |
| `brightness` | FLOAT | `0.0` | 明るい / 暗い。高域と抑揚の幅 |
| `energy` | FLOAT | `0.0` | 元気 / 控えめ。抑揚の幅、話速、ピッチ、高域 |
| `softness` | FLOAT | `0.0` | 力の抜けた柔らかい声 / くっきりした声 |
| `composure` | FLOAT | `0.0` | 落ち着いてゆっくり / 落ち着きがなく速い。抑揚の幅と話速 |
| `similarity_cfg` | FLOAT | `0.5` | Seed-VCのsimilarity CFG |
| `intelligibility_cfg` | FLOAT | `0.5` | Seed-VCのintelligibility CFG |
| `diffusion_steps` | INT | `0` | `0` でSeed-VCをバイパス。`1` 以上でSeed-VCをそのステップ数で実行 |

`audio` と `acting_audio` に使う音声の権利や利用条件は、利用者が確認してください。persona軸やSeed-VCで加工しても、元の話者の声の特徴は残ることがあります。

persona軸は `-1.0` から `+1.0` まで指定できます。

通常は `-0.5` から `+0.5` の範囲から始めるのがおすすめです。`-1.0` と `+1.0` は、その軸の最大の強さです。複数の軸を組み合わせられます。声の自然さを保つため、合計した抑揚と高域の変化には上限があります。

全軸が `0` で `diffusion_steps = 0` の場合、出力はモノラルにした元音声です。

`diffusion_steps` が `0` の間、`similarity_cfg` と `intelligibility_cfg` は効果がありません。

### 出力

| 出力 | 型 | 説明 |
| --- | --- | --- |
| `persona_ref_audio` | AUDIO | persona参照音声。DSPの結果、または `diffusion_steps` が `1` 以上ならSeed-VCの出力 |
| `dsp_preview_audio` | AUDIO | Seed-VCに渡す前のDSPのみの中間音声 |
| `metadata_json` | STRING | パラメータ、DSP値、Seed-VC設定、音声情報 |

`dsp_preview_audio` は、Seed-VCに渡す前にpersona軸が元音声をどの程度変えているか確認するために便利です。`diffusion_steps` が `0` の場合、2つの音声出力は同じです。

## Unload PersonaPalette

`Unload PersonaPalette` は、ワークフロー実行後にPersonaPaletteのキャッシュ済みモデルメモリを解放するための任意のパススルーoutputノードです。

`unload_now=true` にしてキューに入れると、キャッシュ済みのSeed-VCモデルをアンロードします。モデルを保持している方が2回目以降のPersonaPalette実行は速いため、他の作業のためにVRAMを空けたい場合だけ使ってください。

入力:

| 入力 | 型 | デフォルト | 説明 |
| --- | --- | ---: | --- |
| `unload_now` | BOOL | `False` | trueの場合、キャッシュ済みPersonaPaletteモデルをアンロード |
| `trigger` | `*` | optional | 実行順を制御するためのパススルー入力 |

出力:

| 出力 | 型 | 説明 |
| --- | --- | --- |
| `trigger` | `*` | パススルー入力をそのまま返します |

## Irodori-TTS Ref Connector

`Irodori-TTS Ref Connector` は、`persona_ref_audio` を Irodori-TTS samplerノード向けの参照設定出力へ変換します。

[ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS) のIrodori-TTS v5用ノードでは使いません。v5用ノードは、参照設定ではなくファイルを受け取るためです。`persona_ref_audio` を保存し、そのファイルをComfyUIの `input` フォルダに置いて、`IrodoriTTS-v5 Voice` の `ref_audio` で選んでください。

関連するIrodori-TTSプロジェクト:

- [Aratako/Irodori-TTS-500M](https://huggingface.co/Aratako/Irodori-TTS-500M): Irodori-TTS 500Mモデル。
- [Aratako/Irodori-TTS-500M-v2](https://huggingface.co/Aratako/Irodori-TTS-500M-v2): Irodori-TTS 500M v2モデル。
- jupo-ai/comfy_IrodoriTTS: Irodori-TTS用ComfyUIラッパー（現在公開されていない）。
- [kantan-kanto/ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS): Irodori-TTS v2とv5を使い、キャラクターごとの声で台詞をまとめて音声化するComfyUIカスタムノード。

入力:

| 入力 | 型 | デフォルト | 説明 |
| --- | --- | ---: | --- |
| `persona_ref_audio` | AUDIO | required | PersonaPaletteの `persona_ref_audio` から接続 |
| `normalize_ref_audio` | BOOL | `False` | 有効にすると `ref_normalize_db` を `-16.0` に設定 |
| `max_ref_seconds` | FLOAT | `30.0` | Irodori-TTSへ渡す参照音声の最大秒数 |

出力:

| 出力 | 型 | 説明 |
| --- | --- | --- |
| `irodori_ref_config` | `IRODORI_REF_CONFIG` | IrodoriTTS Sampler用 |
| `irodori_v2_ref_config` | `IRODORI_V2_REF_CONFIG` | IrodoriTTS-v2 Sampler用 |

## 最初に試す設定

`diffusion_steps` は `0` のまま、軸を1つずつ `+0.5` か `-0.5` から試してください。その後で軸を組み合わせます。次の値は出発点の例です。

| 印象 | Youth | Brightness | Energy | Softness | Composure |
| --- | ---: | ---: | ---: | ---: | ---: |
| 明るく元気（サンプルワークフロー） | `0.3` | `0.6` | `0.6` | `0` | `0` |
| 若く柔らかい | `0.7` | `0` | `0` | `0.6` | `0` |
| 大人びて落ち着いた | `-0.8` | `0` | `0` | `0` | `0.6` |

- 変化が弱い場合は、軸の値を `-1.0` または `+1.0` に近づけてください。
- 不自然に聞こえる場合は、最も強い軸から下げてください。複数の軸を組み合わせたときは特に有効です。
- 元音声には、1人の話者のきれいな録音を使ってください。元音声のかすれや雑音は結果にも残ります。
- TTSを通した音声も確認してください。変化がどの程度残るかはTTSモデルによって異なります。

### 別の音声の演技をさせる場合

演技の良い音声を `acting_audio` につなぎ、`diffusion_steps` を `30` から `50` にしてください。persona軸で調整した `audio` の声が、`acting_audio` のセリフと間で話します。抑揚はおおまかに引き継がれます。2つの音声が同じ内容である必要はありません。

- どちらの入力にも、1人の話者のきれいな録音を使ってください。`audio` の長さは10秒から20秒程度が目安です。
- Seed-VCが一度に扱えるのは、2つの音声を合わせて約30秒です。PersonaPaletteは収まるように声の見本を短くしますが、最低10秒は使います。そのため、約20秒を超える演技は分割して生成され、不安定になることがあります。
- 間は `acting_audio` で決まるため、`Energy` と `Composure` による話速の変化は反映されません。
- 声全体の高さは `audio` の声に従います。
- 結果は生成のたびに変わります。CFGは両方 `0.5` から始め、数回生成して良いものを選んでください。

### `acting_audio` なしでSeed-VCを使う場合

`acting_audio` をつながない場合、Seed-VCの使い方は `v0.1.1` までと同じです（persona軸の処理は変わったため、結果は同じになりません）。Seed-VCが学習した自然音声の表現空間を利用して、DSP変換後の音声をより自然な音声へ近づけることを目指したものですが、現状ではSeed-VCを使わない `dsp_preview_audio` のほうが自然です。

試す場合は、`diffusion_steps` を `50` 程度にして、`persona_ref_audio` と `dsp_preview_audio` を比べてください。

- Seed-VCは元音声のタイミングを保つため、`Energy` と `Composure` による話速の変化は失われます。
- Seed-VCでアクセントや抑揚が変わりすぎる場合は、`similarity_cfg` を下げてみてください。
- 発音が硬すぎる、または人工的に感じる場合は、`intelligibility_cfg` を下げてみてください。

## インストール

このリポジトリをComfyUIの `custom_nodes` ディレクトリへcloneします。

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/kantan-kanto/ComfyUI-PersonaPalette
```

ComfyUIで使っているPython環境に依存パッケージをインストールします。

```bash
pip install -r ComfyUI-PersonaPalette/requirements.txt
```

インストール後、ComfyUIを再起動してください。

## Seed-VCモデルファイル

これらのファイルは、`diffusion_steps` が `1` 以上の場合だけ必要です。

PersonaPaletteはSeed-VCモデルを自動ダウンロードしません。手動でダウンロードして、次の場所に配置してください。

```text
ComfyUI/models/seedvc/
```

必要なファイル:

| 配置先 | ダウンロード元 | 必要なファイル |
| --- | --- | --- |
| `ComfyUI/models/seedvc/v2/` | [Plachta/Seed-VC v2](https://huggingface.co/Plachta/Seed-VC/tree/main/v2) | `ar_base.pth`, `cfm_small.pth` |
| `ComfyUI/models/seedvc/hf/whisper-small/` | [openai/whisper-small](https://huggingface.co/openai/whisper-small) | リポジトリ全体 |
| `ComfyUI/models/seedvc/hf/hubert-large-ll60k/` | [facebook/hubert-large-ll60k](https://huggingface.co/facebook/hubert-large-ll60k) | リポジトリ全体 |
| `ComfyUI/models/seedvc/hf/ASTRAL-quantization/` | [Plachta/ASTRAL-quantization](https://huggingface.co/Plachta/ASTRAL-quantization) | `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth` |
| `ComfyUI/models/seedvc/hf/campplus/` | [funasr/campplus](https://huggingface.co/funasr/campplus) | `campplus_cn_common.bin` |
| `ComfyUI/models/seedvc/hf/bigvgan_v2_22khz_80band_256x/` | [nvidia/bigvgan_v2_22khz_80band_256x](https://huggingface.co/nvidia/bigvgan_v2_22khz_80band_256x) | `config.json`, `bigvgan_generator.pt` |

Hugging Faceリポジトリを `git clone` する場合は、上記のフォルダ名になるように配置してください。PersonaPaletteは、`whisper-small`、`hubert-large-ll60k`、`ASTRAL-quantization`、`campplus`、`bigvgan_v2_22khz_80band_256x` など、一般的なclone時のフォルダ名も受け付けます。

## メモ

- Seed-VCは、PyTorchが対応していればNVIDIA、Apple、IntelのGPUを使います。CPUでの実行は遅くなることがあり、特に長い音声では時間がかかります。
- Seed-VCの出力は一般的に `22050 Hz` です。そのため、`44100 Hz` や `48000 Hz` の元音声やDSPプレビューより、生成されるWAVファイルが小さくなることがあります。
- `persona_ref_audio` はAUDIO出力です。下流のIrodori-TTS samplerが `ref_audio_config` を必要とする場合は、`Irodori-TTS Ref Connector` を使ってください。
- persona軸は経験的な音声デザイン用コントロールであり、厳密な心理測定ではありません。
- persona軸の効き方は、今後のバージョンで変わることがあります。変更点は [CHANGELOG.md](CHANGELOG.md) を確認してください。同じ結果を保ちたい場合は、使用しているバージョンを記録しておいてください。

## サードパーティコード

このリポジトリはSeed-VCの一部を同梱し、PersonaPalette向けに調整しています。サードパーティの帰属情報とローカル変更点については [AUTHORS.md](AUTHORS.md) を参照してください。
