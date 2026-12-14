
"""Knowledge retrieval for HomeMind AI."""

from pathlib import Path
from dataclasses import dataclass
import chromadb


ROOT_DIR = Path(__file__).resolve().parent.parent

KNOWLEDGE_DIR = ROOT_DIR / "knowledge"
DB_DIR = ROOT_DIR / ".chroma"


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict


def load_chunks():

    chunks = []

    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):

        text = path.read_text(encoding="utf-8-sig")
        sections = text.split("\n## ")
        document_title = sections[0].strip()

        for index, section in enumerate(sections[1:], start=1):

            title, _, body = section.partition("\n")

            if not body.strip():
                continue

            chunks.append(
                Chunk(
                    id=f"{path.stem}_{index}",
                    text=f"{document_title}\n{title}\n{body.strip()}",
                    metadata={
                        "source": path.name,
                        "topic": title.strip()
                    }
                )
            )

    return chunks


def get_collection():

    client = chromadb.PersistentClient(
        path=str(DB_DIR)
    )

    return client.get_or_create_collection(
        name="homemind_knowledge"
    )


def offline_stage():

    chunks = load_chunks()

    if not chunks:
        raise ValueError("No knowledge chunks found")

    collection = get_collection()

    collection.upsert(
        ids=[chunk.id for chunk in chunks],
        documents=[chunk.text for chunk in chunks],
        metadatas=[chunk.metadata for chunk in chunks]
    )

    print("Total chunks:", len(chunks))
    print("Stored chunks:", collection.count())

    sample = collection.get(
        ids=[chunks[0].id],
        include=["embeddings"]
    )

    print(
        "Embedding dimensions:",
        len(sample["embeddings"][0])
    )


if __name__ == "__main__":

    offline_stage()



def retrieve_chunks(query):

    collection = get_collection()

    results = collection.query(
        query_texts=[normalize_query(query)],
        n_results=3
    )

    return results["documents"][0]


def online_stage(query):

    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv(override=True)

    chunks = retrieve_chunks(query)

    context = "\n\n---\n\n".join(chunks)

    client = OpenAI(
        timeout=60.0,
        max_retries=2
    )

    response = client.chat.completions.create(
        model="gemini-3.5-flash-lite",
        messages=[
            {
                "role": "system",
                "content": (
                    "Answer using only the retrieved "
                    "information below. "
                    "If the information does not contain "
                    "the answer, say that you do not know. "
                    "Answer in Hebrew.\n\n"
                    f"Retrieved information:\n{context}"
                )
            },
            {
                "role": "user",
                "content": query
            }
        ]
    )

    return response.choices[0].message.content


def normalize_query(query):

    from dotenv import load_dotenv
    from openai import OpenAI

    if not any("\u0590" <= char <= "\u05FF" for char in query):
        return query

    load_dotenv(override=True)

    client = OpenAI(
        timeout=60.0,
        max_retries=2
    )

    response = client.chat.completions.create(
        model="gemini-3.5-flash-lite",
        messages=[
            {
                "role": "system",
                "content": (
                    "Translate the search query into English. "
                    "Preserve its meaning. "
                    "Return only the translated query."
                )
            },
            {
                "role": "user",
                "content": query
            }
        ]
    )

    translated = response.choices[0].message.content

    if not translated or not translated.strip():
        raise ValueError("Translation failed")

    return translated.strip()