# リネージのファイルの形

`output/<サブシステム名>/lineage/` に、次の 5 つを作る。ほかのファイルは作らない。

| ファイル | 1 行が表すもの |
|---|---|
| `datasets.csv` | テーブルやファイル 1 つ |
| `columns.csv` | テーブルやファイルの項目 1 つ |
| `processes.csv` | 処理 1 つ（ジョブネット、ジョブ、シェル、パッケージ、サブプログラム） |
| `calls.csv` | 呼び出し 1 つ（誰が誰を呼ぶか） |
| `edges.csv` | 流れ 1 つ（出力の項目 1 つに対する、値のもと 1 つ。または行の有無を決める条件） |

## 書き方

- 文字コードは UTF-8（BOM なし）。改行は LF。1 行めは見出し行で、下の表の欄の名前を、この順で、カンマで区切って書く。
- 値にカンマ、二重引用符、改行があるセルは、二重引用符で囲む。セルの中の二重引用符は 2 つ重ねる。迷ったら、文章の入るセル（`transform`、`note`、`logical_name`）はいつも二重引用符で囲む。セルの中に改行は入れない。
- 空の値は、何も書かない（`-` や `なし` を書かない）。
- 決められた値（`kind`、`role`、`source_kind`、`mark` など）は、下の表の文字のとおりに書く。
- 名前（テーブル、列、サブプログラム）は、ソースや DDL の物理名を、設計書に書かれている大文字・小文字のまま書く。
- 複数の値を 1 つのセルに入れる欄（`condition_columns`、`issue`、`evidence`）は、`;` で区切る。空白は入れない。

### 根拠（`evidence`）の形

`<入力のフォルダからの道>:<行>` または `<道>:<開始行>-<終了行>`。複数は `;` で区切る。

```text
plsql/URI_SHUKEI_PKG.pkb:120-134;plsql/URI_SHUKEI_PKG.pkb:210;ddl/URI_SHUKEI.sql:5
```

- 道は `input/<サブシステム名>/` からの相対で書く（`plsql/…`、`ddl/…`、`shell/…`、`jobnet/…`）。論理名や説明は付けない。
- 同じファイルの離れた行は、ファイルの名前を繰り返して別々に書く（`pkb:19, 34` のように略さない）。
- `data/` のファイルは根拠にしない。

## datasets.csv

見出し行: `dataset,logical_name,logical_mark,kind,role,evidence,note`

| 欄 | 中身 |
|---|---|
| `dataset` | 物理名。ファイルは、設計書に書かれている名前（`uri010_<処理日>.log` など）。`unknown` で物理名が無いものは `<呼び出し先> の記録先` のように書く |
| `logical_name` | 論理名（棚卸しの「論理名の一覧」のとおり）。無ければ空 |
| `logical_mark` | `事実` / `推測`。論理名が空なら空 |
| `kind` | `table`（テーブル、ビュー）/ `file`（ファイル）/ `unknown`（書き先や中身が渡されていない） |
| `role` | `input`（入口）/ `output`（最終的な出力）/ `ops_output`（運用向けの出力）/ `intermediate`（中間） |
| `evidence` | 定義の場所（DDL の範囲、ファイルを作るシェルの行）。`unknown` は、それを呼ぶ行 |
| `note` | 添え書き（読む側が入力に無い、何が渡されていない、など）。無ければ空 |

## columns.csv

見出し行: `dataset,column,ordinal,data_type,nullable,key,logical_name,logical_mark,evidence`

| 欄 | 中身 |
|---|---|
| `dataset` | `datasets.csv` の `dataset` |
| `column` | 項目の物理名 |
| `ordinal` | 定義の中での順番（1 から） |
| `data_type` | DDL の型のまま（`NUMBER(13,2)`、`VARCHAR2(4)`、`DATE`） |
| `nullable` | `N`（`NOT NULL`）/ `Y` |
| `key` | 主キーの列は `PK`。それ以外は空 |
| `logical_name` | 論理名。無ければ空 |
| `logical_mark` | `事実`（DDL のコメントや資料にある）/ `推測`。論理名が空なら空 |
| `evidence` | その列の定義の行 |

## processes.csv

見出し行: `process,kind,parent,logical_name,logical_mark,evidence`

| 欄 | 中身 |
|---|---|
| `process` | 処理の名前。ジョブネットは名前のまま、ジョブは `<ジョブネット>/<ジョブ>`、シェルはファイルの名前、パッケージは名前のまま、サブプログラムは `<パッケージ>.<サブプログラム>`、初期化部は `<パッケージ>.#init`、トリガーは名前のまま |
| `kind` | `jobnet` / `job` / `shell` / `package` / `subprogram` / `init`（パッケージの初期化部）/ `trigger`（トリガー）/ `external`（渡されていない呼び出し先） |
| `parent` | 入れ物の処理。ジョブならジョブネット、サブプログラムと初期化部ならパッケージ。トリガーは空。無ければ空 |
| `logical_name` | 論理名。無ければ空 |
| `logical_mark` | `事実` / `推測`。論理名が空なら空 |
| `evidence` | 定義の範囲。`external` は空でよい |

## calls.csv

見出し行: `caller,callee,note,evidence`

| 欄 | 中身 |
|---|---|
| `caller` | 呼ぶ側（`processes.csv` の `process`） |
| `callee` | 呼ばれる側（同上） |
| `note` | 添え書き（回数、渡す値、条件）。無ければ空 |
| `evidence` | 呼ぶ行 |

## edges.csv

見出し行: `edge_id,target_dataset,target_column,source_kind,source_dataset,source_column,condition_columns,process,transform,mark,issue,evidence`

| 欄 | 中身 |
|---|---|
| `edge_id` | 行の中身から作る名前。`<target_dataset>.<target_column><-<もと>@<process>` の形で、<もと> は、`source_kind` が `column` なら `<source_dataset>.<source_column>`、`constant` なら `constant(<定数の値>)`（値は、ソースに書かれたとおりに引用符も付けて書く。例: `constant('W')`、`constant(0)`。30 文字を超える値は先頭の 30 文字まで）、それ以外は `source_kind` の値（`system`、`condition` など）。名前は、ほかの欄に書いたとおりの文字で書く。同じ名前の行が 2 つ以上できるとき（同じ処理が同じ出力に書く文を 2 つ持ち、行の条件の行が 2 つある、など）は、根拠の最初の行番号の小さい順に（行の条件の行は、書く文の行番号の小さい順に）、2 つめから `#2`、`#3` を末尾に付ける。通し番号（`E001` など）は使わない。作り直しても、中身が同じ行は同じ `edge_id` になる |
| `target_dataset` | 書かれるテーブルやファイル |
| `target_column` | 書かれる項目。行の有無を決める条件の行は `*` |
| `source_kind` | 下の表 |
| `source_dataset` | `source_kind` が `column` のときだけ、もとのテーブルやファイル。それ以外は空 |
| `source_column` | `source_kind` が `column` のときだけ、もとの項目。それ以外は空 |
| `condition_columns` | この項目の値を選ぶ・切り替えるために読む列。`<テーブル>.<列>` を `;` で並べる。無ければ空 |
| `process` | この出力に書く文があるサブプログラム（`processes.csv` の `process`） |
| `transform` | 編集の内容を、通った順に 1 行で。定数と関数は実際の文のとおりに |
| `mark` | `事実` / `推測` / `不明` |
| `issue` | 関わる `99-open-issues.md` の番号（`D1;B2`）。無ければ空 |
| `evidence` | 根拠の行 |

### source_kind

| 値 | 意味 | `source_dataset`・`source_column` |
|---|---|---|
| `column` | テーブルやファイルの項目の値がもとになる（そのまま、または編集して） | 書く |
| `system` | システムの値（`SYSDATE`、シーケンス、シェルの `date` など） | 空 |
| `constant` | ソースに書かれた固定の値 | 空（値は `transform` に書く） |
| `argument` | 外から渡された引数の値（ジョブの定義やシェルの引数）。もとをたどると列やシステムの値に行き着くなら、そちらを使う | 空 |
| `derived` | 処理が数えたり並べたりして作った値で、どの列の値でもないもの（件数、連番、順位、フラグなど）。数え方・並べ方を決める列は `condition_columns` に書く | 空 |
| `none` | 値が入らない（設定する文が無い）、またはたどれなかった | 空（理由は `transform` に書く） |
| `condition` | 行の有無を決める条件。`target_column` は `*`、列は `condition_columns` に書く。列によらない条件（例外が起きると後の行が出ない、実行ごとに 1 行、など）は `condition_columns` を空にして `transform` に書く | 空 |

### 例（別のサブシステムのもの）

```csv
edge_id,target_dataset,target_column,source_kind,source_dataset,source_column,condition_columns,process,transform,mark,issue,evidence
URI_SHUKEI.tenpo_cd<-URI_MEISAI.tenpo_cd@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,tenpo_cd,column,URI_MEISAI,tenpo_cd,,URI_SHUKEI_PKG.SHUKEI,"そのまま移送（GROUP BY のキー）",事実,,plsql/URI_SHUKEI_PKG.pkb:40-52
URI_SHUKEI.uriage_gaku<-URI_MEISAI.kingaku@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,uriage_gaku,column,URI_MEISAI,kingaku,URI_MEISAI.uriage_bi;URI_MEISAI.kbn,URI_SHUKEI_PKG.SHUKEI,"kbn = '1' の行の kingaku を SUM し、NVL で 0 にする",事実,B2,plsql/URI_SHUKEI_PKG.pkb:40-52
URI_SHUKEI.zeikomi_gaku<-URI_MEISAI.kingaku@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,zeikomi_gaku,column,URI_MEISAI,kingaku,URI_MEISAI.uriage_bi,URI_SHUKEI_PKG.SHUKEI,"SUM(kingaku) に ZEI_MST.zeiritsu を掛け、TRUNC で切り捨てる（コメントは四捨五入）",事実,D1,plsql/URI_SHUKEI_PKG.pkb:55-58
URI_SHUKEI.zeikomi_gaku<-ZEI_MST.zeiritsu@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,zeikomi_gaku,column,ZEI_MST,zeiritsu,ZEI_MST.tekiyo_bi,URI_SHUKEI_PKG.SHUKEI,"SUM(kingaku) に掛ける税率。適用日が処理日以前で最も新しい行",事実,D1,plsql/URI_SHUKEI_PKG.pkb:30-36;plsql/URI_SHUKEI_PKG.pkb:55-58
URI_SHUKEI.toroku_bi<-system@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,toroku_bi,system,,,,URI_SHUKEI_PKG.SHUKEI,"SYSDATE をそのまま登録する",事実,,plsql/URI_SHUKEI_PKG.pkb:60
URI_SHUKEI.*<-condition@URI_SHUKEI_PKG.SHUKEI,URI_SHUKEI,*,condition,,,URI_MEISAI.uriage_bi;URI_MEISAI.torikeshi_flg,URI_SHUKEI_PKG.SHUKEI,"uriage_bi = 処理日、torikeshi_flg = '0' の明細だけを、店舗ごとに 1 行にまとめる",事実,,plsql/URI_SHUKEI_PKG.pkb:40-52
```
