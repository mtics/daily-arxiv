import arxiv

from tools import tool, private


class Paper:

    def __init__(self, result: arxiv.Result, translated=False):
        """
        Initialize a paper object.
        :type result: arxiv.Result
        """
        self.title = result.title

        ver_pos = result.get_short_id().find('v')
        self.id = result.get_short_id() if ver_pos == -1 else result.get_short_id()[:ver_pos]

        self.categories = result.categories
        self.primary_category = result.primary_category
        self.doi = result.doi
        self.journal_ref = result.journal_ref
        self.published_date = result.published
        self.authors = ', '.join([author.name for author in result.authors])
        self.abstract = result.summary.replace("\n", " ")
        self.link = "https://arxiv.org/abs/" + self.id
        self.published = result.published

        self.__change_code()

        self.cn = self.__translate() if translated else None
        self.translated = translated

        # self.translated = False
        # self.translator = None

    def __translate(self):
        """
        Translate the title and abstract of the paper.
        :return:
        """
        # self.cn = {'title': tool.translator(self.title, private.TOKEN_CAIYUN),
        #            'abstract': tool.translator(self.abstract, private.TOKEN_CAIYUN)}
        cn = {
            'title': tool.translator(self.title, private.TOKEN_CHATGPT),
            'abstract': tool.translator(self.abstract, private.TOKEN_CHATGPT)
        }

        return cn

    def __change_code(self):
        """
        Change the code of the paper.
        :return:
        """
        attributes = dir(self)

        for attr in attributes:
            if not attr.startswith('_'):
                attr_value = getattr(self, attr)
                if isinstance(attr_value, str):
                    attr_value = attr_value.encode('utf-8').decode('utf-8')
                    setattr(self, attr, attr_value)
                elif isinstance(attr_value, list):
                    for i in range(len(attr_value)):
                        attr_value[i] = attr_value[i].encode('utf-8').decode('utf-8')
                    setattr(self, attr, attr_value)
