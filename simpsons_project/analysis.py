import pandas as pd
import re
from collections import Counter
import math
import os

FILLER_WORDS = {
    "oh", "ohh", "ohhh",
    "uh", "um", "umm", "er",
    "ah", "ahhh", "eh", "huh",
    "ooh", "oooh", "ooo", "oo",
    "hm", "hmm", "hmmm", "mmm", "mmmm",
    "heh", "ho",
    "ugh", "aieeee", "d'oh", "wha",
    "ba", "la", "doo", "dee", "da", "de", 
    "heh", "ho", "whoa",
}

df = pd.read_csv("data/processed/annotated_dataset.csv")

# Overall: what share of all 1,400 lines falls in each topic?
print((df["topic"].value_counts(normalize=True) * 100).round(1))

# Per character: number of lines in each topic
counts = pd.crosstab(df["character"], df["topic"])
print(counts)

# Per character: percentage of that character's lines in each topic (each row adds to 100)
percent = pd.crosstab(df["character"], df["topic"], normalize="index") * 100

# Per topic: percentage of that topic's lines that come from each character (each column adds to 100)
topic_share = pd.crosstab(df["character"], df["topic"], normalize="columns") * 100

print(topic_share.round(1))
print(percent.round(1))

# ---------- Save the distribution tables ----------
os.makedirs("results", exist_ok=True)

overall = (df["topic"].value_counts(normalize=True) * 100).round(1)
overall.to_csv("results/topic_distribution_overall.csv")
counts.to_csv("results/character_topic_counts.csv")
percent.round(1).to_csv("results/character_topic_percent.csv")
topic_share.round(1).to_csv("results/character_share_of_topic.csv")

# ---------- TF-IDF part 1: count words per topic ----------

def tokenize(text):
    # lowercase the line, then pull out every run of letters/apostrophes as a word
    words = re.findall(r"[a-z']+", text.lower())
    # drop interjections / vocal sounds (see FILLER_WORDS at the top)
    return [w for w in words if w not in FILLER_WORDS]

word_counts = {}                                  # will map topic -> word counts
for topic, group in df.groupby("topic"):          # loop over the lines one topic at a time
    counter = Counter()
    for line in group["dialogue"]:
        counter.update(tokenize(line))            # add this line's words to the topic's tally
    word_counts[topic] = counter

# Check: show the 5 most common words in each topic
for topic, counter in word_counts.items():
    print(topic, counter.most_common(5))


# ---------- TF-IDF part 2: score words and keep the top 10 per topic ----------

N = len(word_counts)                     # number of topics (7)

# For each word, count how many topics it appears in at least once
topics_containing = Counter()
for counter in word_counts.values():
    topics_containing.update(counter.keys())   # .keys() = each distinct word, counted once per topic

tfidf_rows = []
top_words = {}
for topic, counter in word_counts.items():
    scores = {}
    for word, tf in counter.items():
        idf = math.log(N / topics_containing[word])
        scores[word] = tf * idf
    top10 = sorted(scores, key=scores.get, reverse=True)[:10]
    top_words[topic] = top10
    for rank, w in enumerate(top10, start=1):
        tfidf_rows.append({"topic": topic, "rank": rank, "word": w, "score": round(scores[w], 2)})
    print(topic, [(w, round(scores[w], 2)) for w in top10])
tfidf_df = pd.DataFrame(tfidf_rows)
tfidf_df.to_csv("results/tfidf_top10.csv", index=False)

# ---------- Save everything into one Excel file, one table per tab ----------
with pd.ExcelWriter("results/analysis_results.xlsx") as writer:
    overall.to_excel(writer, sheet_name="Overall distribution")
    counts.to_excel(writer, sheet_name="Counts by character")
    percent.round(1).to_excel(writer, sheet_name="Percent by character")
    topic_share.round(1).to_excel(writer, sheet_name="Character share of topic")
    tfidf_df.to_excel(writer, sheet_name="TF-IDF top 10", index=False)

# ---------- Save each topic's lines for the LLM summaries ----------
os.makedirs("results/topic_lines", exist_ok=True)
for topic, group in df.groupby("topic"):
    filename = topic.replace("/", "_") + ".txt"
    with open(f"results/topic_lines/{filename}", "w", encoding="utf-8") as f:
        f.write("\n".join(group["dialogue"]))
    print("saved", filename, len(group))