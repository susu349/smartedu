import json
import logging
from pathlib import Path

from env.settings import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


class ChapterInsertionMapper:
    """根据 title.json 与 index.json 生成分章 insertion.json。"""

    def __init__(self, path, outdir=None):
        s = get_settings()
        self.Ocr_Output_dir = Path(outdir) if outdir is not None else s.output_dir
        self.ocr_input_dir = Path(path).resolve()
        self.pdf_name = self.ocr_input_dir.stem  # PDF/MD文件名（不含后缀）


        # 定义各类文件路径（优化命名+路径拼接）
        self.temp_base_dir = self.Ocr_Output_dir / self.pdf_name / 'auto'
        self.md_path = self.temp_base_dir / f'{self.pdf_name}.md'
        self.title_path = self.temp_base_dir / 'title.json'
        self.index_path = self.temp_base_dir / 'index.json'
        self.insertion_path = self.temp_base_dir / 'insertion.json'

        # 校验必要文件是否存在
        self._check_necessary_files()

    def _check_necessary_files(self):
        """校验title.json和index.json是否存在"""
        necessary_files = [self.title_path, self.index_path]
        for file in necessary_files:
            if not file.exists():
                raise FileNotFoundError(f"必要文件不存在：{file}")
            if not file.is_file():
                raise IsADirectoryError(f"路径不是文件：{file}")
        logging.info("所有必要文件校验通过")

    def return_section(self, title: dict) -> list:
        """提取title中的所有章节名称（修复返回值）"""
        data_list = []
        for i in title:
            chapter_dict_list = title[i]
            for chapter_dict in chapter_dict_list:
                for chapter_name in chapter_dict:
                    sub_items = chapter_dict[chapter_name]
                    for item in sub_items:
                        if isinstance(item, dict):  # 更优雅的类型判断
                            data_list.extend(item.keys())
                        else:
                            data_list.append(item)
        return data_list  # 补充返回值

    def main(self):
        """核心逻辑：按章节拆分index数据并写入insertion.json"""
        try:
            # 读取JSON文件（添加异常处理）
            with open(self.title_path, 'r', encoding='utf-8') as f:
                title = json.load(f)
            with open(self.index_path, 'r', encoding='utf-8') as f:
                index = json.load(f)

            # 转换index为列表，方便切片（有序）
            index_items = list(index.items())
            total_index_count = len(index_items)
            logging.info(f"索引数据总数：{total_index_count}")

            # 解析title，获取各章节对应的条目数
            book_name = next(iter(title.keys()))  # 获取唯一的书名键
            chapter_title_list = []  # 章节标题列表
            chapter_item_counts = []  # 各章节对应的条目数

            for chapter_dict in title[book_name]:
                for chapter_name, sub_items in chapter_dict.items():
                    chapter_title_list.append(chapter_name)
                    chapter_item_counts.append(len(sub_items))  # 直接获取条目数，简化逻辑

            logging.info(f"章节列表：{chapter_title_list}")
            logging.info(f"各章节条目数：{chapter_item_counts}")

            # 按章节拆分索引数据
            insertion_data = {book_name: []}
            current_start = 0  # 当前索引起始位置

            for idx, chapter_name in enumerate(chapter_title_list):
                item_count = chapter_item_counts[idx]
                # 计算切片结束位置（核心修复：start + count）
                current_end = current_start + item_count

                # 防止索引越界
                if current_end > total_index_count:
                    logging.warning(f"章节【{chapter_name}】条目数超出索引总数，已截断")
                    current_end = total_index_count

                # 提取当前章节的索引数据
                chapter_index_items = index_items[current_start:current_end]
                chapter_index_dict = {k: v for k, v in chapter_index_items}

                # 构建章节数据
                chapter_data = {chapter_name: chapter_index_dict}
                insertion_data[book_name].append(chapter_data)

                # 更新起始位置
                current_start = current_end

            # 写入结果文件
            with open(self.insertion_path, 'w', encoding='utf-8') as f:
                json.dump(insertion_data, f, ensure_ascii=False, indent=4)

            logging.info(f"处理完成！结果已写入：{self.insertion_path}")
            return insertion_data

        except json.JSONDecodeError as e:
            logging.error(f"JSON文件解析错误：{e}")
            raise
        except Exception as e:
            logging.error(f"处理过程出错：{e}")
            raise


Trans = ChapterInsertionMapper

if __name__ == "__main__":
    try:
        ChapterInsertionMapper(
            path=r"1773294786006_数据结构(C语言) (周颜军) (z-library.sk, 1lib.sk, z-lib.sk).pdf"
        ).main()
    except Exception as e:
        logging.error("程序执行失败：%s", e)