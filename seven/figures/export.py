from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
ORDER = ("pipeline","fetch","immediate","add","bypass","stores","load-branch",
         "exit","jump","retarget","drain","load-path","prediction","timing",
         "placement","supply","ori","copy","short","ecall","ebreak")

if __name__ == "__main__":
    with pymupdf.open(HERE/"build/figures.pdf") as document:
        if len(document) != len(ORDER):
            raise ValueError("Check the order of the figures in figures.tex")
        for name,page in zip(ORDER,document):
            if page.get_images() or not page.get_drawings():
                raise ValueError(f"{name}: expected a vector drawing")
            factor=1320/page.rect.width
            vector=page.get_svg_image(matrix=pymupdf.Matrix(factor,factor),text_as_path=True)
            (HERE/(name+".svg")).write_text(vector,encoding="utf-8",newline="\n")
