class StopWords:
    """Words too common to say what a question is about, in the console's
    languages. Left out of the keyword half of a search: in a question they match
    nearly every passage, and reciprocal-rank fusion would then put a passage that
    shares only "where" and "are" with the question at the top. The meaning half
    still reads the whole question."""

    WORDS = frozenset(
        """
        a an and are as at be been but by can could did do does for from had has have
        how i if in into is it its me my no not of on or our shall should so than that
        the their them then there these they this to us was we were what when where
        which who whom why will with would you your
        aber als am an auch auf aus bei bin bis das dass dem den der des die du ein
        eine einem einen einer er es für hat habe haben ich ihr im in ist ja kann
        können man mein meine mich mit muss müssen nach nicht noch nur ob oder sein
        sich sie sind so soll sollen über um und uns von vor war was welche wenn wer
        wie wir wird wo zu zum zur
        au aux avec ce ces dans de des du elle en est et il je la le les leur ma mes
        mon ne nous on ou où par pas pour qu que qui sa se ses son sont sur un une vous
        al alla che chi come con da del della dei di e gli ha il in io la le lo mi nel
        non per più quale quando se si sono su tu un una
        """.split()
    )

    @classmethod
    def contains(cls, word: str) -> bool:
        return word.casefold() in cls.WORDS
