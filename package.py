"""打提交包：学号_姓名_Seq2Seq.zip（只含源码、报告、依赖与说明）。"""
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
OUT = os.path.join(ROOT, "10245501462_邱浩峰_Seq2Seq.zip")

INCLUDE = ["code", "report"]
ROOT_FILES = ["report.pdf", "requirements.txt", "README.md"]
SKIP_SUFFIX = (".pyc",)
SKIP_NAMES = {"__pycache__", "data", "results", "figures"}


def main():
    files = []
    for d in INCLUDE:
        for base, dirs, names in os.walk(os.path.join(ROOT, d)):
            dirs[:] = [x for x in dirs if x not in SKIP_NAMES]
            for n in names:
                if n.endswith(SKIP_SUFFIX) or n.startswith("."):
                    continue
                full = os.path.join(base, n)
                files.append((full, os.path.relpath(full, ROOT)))
    for f in ROOT_FILES:
        full = os.path.join(ROOT, f)
        if os.path.exists(full):
            files.append((full, f))

    base = "10245501462_邱浩峰_Seq2Seq"
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for full, rel in sorted(files, key=lambda x: x[1]):
            z.write(full, os.path.join(base, rel))
    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        print(f"打包完成：{OUT}")
        print(f"文件数 {len(files)}，大小 {os.path.getsize(OUT)/1024/1024:.2f} MB，"
              f"校验 {'通过' if bad is None else bad}")
        for n in z.namelist():
            print("  ", n)


if __name__ == "__main__":
    main()
