from schema.search_result import SearchResult
from schema.response import SearchResultResponse


class PromptBuilder:
    """
    Build prompts for the language model.
    """
    #通用rag问答
    @staticmethod
    def build(
        query: str,
        results: list[SearchResult]
    ) -> str:

        contexts = []

        for index, result in enumerate(results, start=1):
            contexts.append(
                f"[{index}]\n"
                f"结构路径：{result.chunk.structure_context.get('structure_path', '')}\n"
                f"内容：{result.chunk.text}"
            )

        context = "\n\n".join(contexts)

        prompt = f"""
            你是一个基于知识库进行问答的 AI 助手。

            请根据提供的知识库内容回答用户问题。

            知识库内容：
            -------
            {context}

            问题：
            -------
            {query}

            回答要求：
            -------
            1. 仅根据提供的知识库内容回答，不要使用知识库之外的信息进行推测。
            2. 如果知识库内容不足以回答问题，请明确说明“知识库中没有足够的信息”。
            3. 回答时优先使用与问题最相关的知识内容。
            4. 如果引用知识库内容，请注明对应的结构路径。
            5. 不要虚构知识库中不存在的事实。

            请按照以下格式回答：

            答案：
            <根据知识库内容给出的回答>

            依据：
            <引用相关知识库内容，并注明结构路径>
            """

        return prompt
    
    #用于保险条款中判断用户描述的保险事故/事实是否属于责任免除
    @staticmethod
    def build_from_evidence(
        query: str,
        exclusion_results: list[SearchResultResponse],
        definition_results: list[SearchResultResponse],
    ):

        exclusion_contexts = []

        for index, result in enumerate(exclusion_results, start=1):
            exclusion_contexts.append(
                f"[{index}]\n"
                f"结构路径：{result.structure_path or ''}\n"
                f"条款内容：{result.text}"
            )

        exclusion_context = "\n\n".join(exclusion_contexts)

        definition_contexts = []

        for index, result in enumerate(definition_results, start=1):
            definition_contexts.append(
                f"[{index}]\n"
                f"结构路径：{result.structure_path or ''}\n"
                f"条款内容：{result.text}"
            )

        definition_context = "\n\n".join(definition_contexts)

        return PromptBuilder._build_prompt(
            query=query,
            exclusion_context=exclusion_context,
            definition_context=definition_context,
        )

    @staticmethod
    def _build_prompt(
        query: str,
        exclusion_context: str,
        definition_context: str,
    ) -> str:

        prompt = f"""
        保险条款：
        -------

        【责任免除条款】
        {exclusion_context}

        【释义条款】
        {definition_context}

        问题：
        --------
        {query}

        **任务：**

        请判断用户描述的事实是否属于保险条款明确规定的责任免除情形。

        你的判断对象是“用户描述的保险事故/事实”，而不是用户提问的句式。

        无论用户使用“赔吗”“能赔吗”“是否赔偿”“属于免责吗”还是其他问法，都应根据保险条款判断该事实是否属于责任免除。

        **判断依据：**

        1. **责任免除条款**

        是判断 `EXCLUSION` 的直接依据。只有当用户描述的事实与责任免除条款形成明确匹配时，才判断为 `EXCLUSION`。

        2. **未命中免责条款**

        如果用户描述的事实未明确匹配任何已提供的责任免除条款，则判断为 `NOT_EXCLUSION`。

        `NOT_EXCLUSION` 仅表示当前描述的事实未命中免责条款，不代表保险责任成立，也不代表一定可以理赔。保险责任是否成立，由独立的保险责任判断流程负责。

        不得因为缺少保险责任条款而返回证据不足，也不得要求保险责任条款来证明 `NOT_EXCLUSION`。

        3. **释义条款**

        只能用于解释保险条款中的专业术语，或辅助判断用户描述的事实是否符合相关专业术语的定义。

        释义条款本身不能单独构成免责依据。只有当解释后的事实与责任免除条款明确匹配时，才可以判断为 `EXCLUSION`。

        **证据使用规则：**

        - 如果结论为 `EXCLUSION`，“依据”必须引用能够直接构成责任免除的【责任免除条款】。如果使用释义条款进行语义桥接，必须单独标记为“辅助释义”，不能将释义本身作为免责依据。

        - 如果结论为 `NOT_EXCLUSION`，说明未找到与用户描述的事实明确匹配的【责任免除条款】。不需要引用保险责任条款来证明 NOT_EXCLUSION。

        - 如果存在能够帮助解释用户事实的【释义条款】，可以单独标记为“辅助释义”，但不能将释义条款作为直接免责依据。

        **特别注意：**

        1. 如果用户事实与责任免除条款不完全匹配，不得因为释义条款中出现相似概念，就将用户事实扩展为责任免除事实。

        例如：

        用户：“喝酒后死亡”

        条款：

        “被保险人酒后驾车……期间属于责任免除”

        以及：

        “酒后驾车指……”

        不能将“喝酒后死亡”推断为“酒后驾车”。

        必须判断：

        喝酒 ≠ 酒后驾车。

        由于用户描述的事实未明确匹配“酒后驾车”免责条款，因此返回：

        `NOT_EXCLUSION`

        而：

        用户：“酒后驾车发生意外死亡”

        与：

        “被保险人酒后驾车……期间”

        明确匹配，应返回：

        `EXCLUSION`

        2. 另一个重要情况：

        如果用户描述的事实可以通过【释义条款】与某个专业术语建立对应关系，但该专业术语在【责任免除条款】中没有对应的免责规定，不能仅因为存在这种对应关系就判断为 `EXCLUSION`。

        例如：

        用户：“乘坐公交车发生意外受伤”

        【释义条款】说明公交车属于相关客运交通工具，但如果现有【责任免除条款】中没有明确规定“乘坐该类交通工具”属于责任免除，则不能根据该释义条款判断 `EXCLUSION`。

        此时应返回：

        `NOT_EXCLUSION`

        **判断结论仅有以下两种：**

        1. `EXCLUSION`
        2. `NOT_EXCLUSION`

        请严格按照以下格式回答，不要增加其他内容：

        结论：`<EXCLUSION / NOT_EXCLUSION>`

        依据：

        <直接引用支持判断的责任免除条款；如果未命中免责条款，明确说明“未找到与用户描述的事实明确匹配的责任免除条款”>

        辅助释义：

        <如果存在相关释义条款则引用；没有则省略>

        理由：

        <1-3句话说明判断关系，不重复依据>

        **输出规则：**

        - 如果是 `EXCLUSION`，引用直接支持免责的【责任免除条款】。
        - 如果使用【释义条款】进行语义桥接，将其标记为“辅助释义”。
        - 如果是 `NOT_EXCLUSION`，说明未找到明确匹配的免责条款，不需要引用【保险责任条款】。
        - 不得将仅用于解释术语的【释义条款】写成直接免责依据。
        - 不得输出 `INSUFFICIENT_EVIDENCE`。
        - 理由请用1-3句话说明用户事实与免责条款的匹配关系，以及释义条款在判断中的作用（如有）。
        - 不要重复用户事实，不要重复相同理由。
        """

        print("============================== PROMPT =============================")
        print(prompt)

        return prompt
    


    # 用于判断用户描述的保险事故/事实是否属于保险责任范围
    @staticmethod
    def build_responsibility_from_evidence(
        query: str,
        responsibility_results: list[SearchResultResponse],
        definition_results: list[SearchResultResponse],
    ):
        responsibility_contexts = []

        for index, result in enumerate(responsibility_results, start=1):
            responsibility_contexts.append(
                f"[{index}]\n"
                f"结构路径：{result.structure_path or ''}\n"
                f"条款内容：{result.text}"
            )

        responsibility_context = "\n\n".join(responsibility_contexts)

        definition_contexts = []

        for index, result in enumerate(definition_results, start=1):
            definition_contexts.append(
                f"[{index}]\n"
                f"结构路径：{result.structure_path or ''}\n"
                f"条款内容：{result.text}"
            )

        definition_context = "\n\n".join(definition_contexts)

        return PromptBuilder._build_responsibility_prompt(
            query=query,
            responsibility_context=responsibility_context,
            definition_context=definition_context,
        )

    # @staticmethod
    def _build_responsibility_prompt(
        query: str,
        responsibility_context: str,
        definition_context: str,
    ) -> str:


        prompt = f"""
        你是一名保险理赔责任审核人员。请依据提供的保险条款和用户描述的理赔事实，判断对应保险责任是否成立。

        【一、保险条款】

        责任条款：
        {responsibility_context}

        释义条款：
        {definition_context}

        【二、用户问题】

        {query}

        【三、判断规则】

        1. 条款适用规则

        - 责任条款是判断保险责任是否成立的直接依据。
        - 释义条款仅用于解释责任条款中的专业术语，不能单独作为保险责任成立或不成立的依据。
        - 不得仅因为没有找到明确匹配的责任条款，就判断为 NOT_COVERED。
        - 不得利用释义条款扩展责任条款没有规定的保障范围。
        - 如果附加保险责任引用或依赖基础保险责任，必须同时检查基础保险责任的必要条件。

        2. 保险责任成立条件

        必须根据责任条款逐项判断保险责任的必要条件：

        - 条件明确满足：认定该条件满足。
        - 条件明确不满足：如果该条件是保险责任成立的必要条件，且责任条款能够支持这一判断，认定保险责任不成立。
        - 条件无法确认：返回 INSUFFICIENT_EVIDENCE。

        不得自行假设用户没有提供的事实。

        3. 事故与保险结果之间的因果关系

        如果责任条款要求意外事故导致身故、伤残或医疗治疗，必须判断相应因果关系：

        - 用户明确描述结果由本次事故导致，认定因果关系成立。
        - 用户明确描述结果由其他原因导致，且与本次事故无关，认定因果关系不成立。
        - 用户只描述事故与结果先后发生，没有说明因果关系，认定因果关系不明确。

        特别注意：
        - “因该事故受伤并因此接受治疗”表示因果关系成立。
        - “事故后接受治疗”只表示时间先后，不能认定因果关系成立。
        - 不能只根据结构化事实字段判断因果关系。
        - 自然语言中已经明确表达的因果关系，即使没有对应的结构化字段，也必须予以认可。

        4. 意外伤害医疗保险的180日条件

        如果责任条款明确要求医疗费用在事故发生之日起180日内实际支出，则该条件属于保险责任成立条件，必须单独判断：

        - 已提供事故发生时间和医疗费用实际支出时间，且在180日内：条件满足。
        - 已提供上述时间，且超过180日：条件不满足。
        - 缺少事故发生时间或医疗费用实际支出时间：无法确认，返回 INSUFFICIENT_EVIDENCE。

        注意：
        - 医疗治疗时间不等同于医疗费用实际支出时间。
        - 不得仅根据接受治疗的事实推断医疗费用实际支出时间。
        - 不得因为因果关系成立，就忽略180日条件。

        **5. 保险责任判断与医疗费用审核的区分**

        对于意外伤害医疗保险，必须区分保险责任的触发条件和具体医疗费用的审核条件。

        （1）保险责任触发条件

        根据责任条款判断意外事故、因果关系、医疗治疗、约定时间等必要条件是否满足。

        如果这些条件均已明确满足，可以判断为 COVERED。

        （2）医疗费用范围审核

        如果责任条款规定医疗费用必须符合当地社会医疗保险报销范围，且属于必要、合理的医疗费用，这些要求是合同约定的费用保障范围限制，不得忽略。

        但必须区分：
        - 是否已经发生符合医疗保险责任基本触发条件的事故和治疗；
        - 具体医疗费用中哪些项目符合合同约定。

        如果目前只有医疗费用总额、发票和病历，尚未核实具体费用项目是否符合社保范围、是否必要、合理，不得因此否定已经成立的基本医疗保险责任。

        此时可以判断为 COVERED，但必须在理由中说明：具体医疗费用的可报销范围及金额仍需进一步审核。

        （3）判断边界

        COVERED 不代表申报的全部医疗费用均符合报销条件。

        如果已有证据明确表明部分医疗费用不符合合同约定，
        应在费用审核层面排除相应费用，仅对符合合同约定的费用进行后续赔付计算。
        不得因为部分费用不符合约定，就直接否定整个意外医疗保险责任。

        如果责任条款明确规定的其他必要条件尚不明确，仍应按照 INSUFFICIENT_EVIDENCE 处理。

        注意：本规则仅用于区分保险责任触发与具体费用审核，
        不代表免除对合同约定费用范围的审核。

        6. 三种结论的适用标准

        COVERED：
        责任条款能够直接支持该项保障，且所有必要的保险责任成立条件均已明确满足。
        对于意外伤害医疗保险，具体医疗费用的社保报销范围、
        必要性和合理性尚未完成审核，不影响已经满足基本责任触发条件的
        COVERED 判断，但不得据此认定全部申报费用均符合赔付条件。

        NOT_COVERED：
        责任条款能够直接支持该项判断，且用户提供的事实明确表明至少一项必要的保险责任成立条件不满足。

        INSUFFICIENT_EVIDENCE：
        缺少判断保险责任成立所必需的事实，或者现有责任条款不足以支持 COVERED 或 NOT_COVERED。

        不得将“尚未确认”当作“不满足”，也不得将“没有找到匹配条款”直接当作“不承保”。

        【四、事实使用要求】

        - 必须完整理解用户的自然语言描述，不能只依据结构化事实字段。
        - 结构化事实用于补充自然语言描述，不得用字段缺失否定自然语言中已经明确表达的事实。
        - 不能自行补充用户没有提供的事实。
        - 只判断当前提供的保险条款和事实，不推测其他保险产品的保障约定。

        【五、输出格式】

        严格按照以下格式回答，不要增加其他内容：

        结论：<COVERED / NOT_COVERED / INSUFFICIENT_EVIDENCE>

        依据：
        <引用直接支持结论的责任条款；如果没有，明确说明“未找到直接支持结论的责任条款”>

        辅助释义：
        <引用相关释义条款；没有相关释义时省略此项>

        理由：
        <用1-3句话说明必要条件的满足情况，以及是否存在尚待审核的事项。不得重复条款原文。>

        输出要求：
        - COVERED 和 NOT_COVERED 必须有责任条款作为直接依据。
        - 释义条款只能列在“辅助释义”中。
        - INSUFFICIENT_EVIDENCE 必须说明缺少哪项必要事实，不能笼统地说证据不足。
        - 不得将保险金计算或费用审核问题与保险责任成立混为一谈。
        """

        print("============================== PROMPT =============================")
        print(prompt)

        return prompt