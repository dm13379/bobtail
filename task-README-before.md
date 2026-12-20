# 二叉树层序遍历

在 Python 3 文件 `solution.py` 中实现 `Solution.levelOrder(root)`。逐层从左到右收集节点值，每层返回一个列表，空树返回 `[]`。

本地定义 `TreeNode`，力扣已提供同名节点类。两者都用 `val` 保存节点值，用 `left` 和 `right` 指向左右子节点，空节点用 `None` 表示。

用 `collections.deque` 做广度优先搜索。每轮开始时固定队列长度，只处理这一层的节点，依次将非空的左、右子节点加入队尾。
