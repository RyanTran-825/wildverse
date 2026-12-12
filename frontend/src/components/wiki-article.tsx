// Toàn văn bài Wikipedia đã tách theo mục (backend lấy qua API TextExtracts).
// Server Component: chỉ hiển thị, không có tương tác ngoài liên kết mục lục và thẻ <details>.

export type ArticleSection = { title: string; level: number; text: string };

type Props = {
  sections: ArticleSection[];
  lang: "vi" | "en";
  contentsLabel: string;
};

function slugify(text: string) {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function Paragraphs({ text, lead = false }: { text: string; lead?: boolean }) {
  return (
    <>
      {text
        .split("\n")
        .filter(Boolean)
        .map((para, i) => (
        <p
          key={i}
          className={
            lead && i === 0
              ? "text-lg leading-relaxed text-forest-900 first-letter:float-left first-letter:mr-2 first-letter:font-display first-letter:text-5xl first-letter:font-semibold first-letter:leading-[0.85] first-letter:text-ember-500"
              : "leading-relaxed text-forest-800"
          }
        >
          {para}
        </p>
      ))}
    </>
  );
}

export function WikiArticle({ sections, lang, contentsLabel }: Props) {
  const [intro, ...rest] = sections[0]?.title === "" ? sections : [undefined, ...sections];
  const mainSections = rest.filter((s): s is ArticleSection => !!s && s.level === 2);

  return (
    <div lang={lang} className="space-y-5">
      {intro && <Paragraphs text={intro.text} lead />}

      {/* Mục lục: chỉ các mục chính, nhảy tới mục khi bấm */}
      {mainSections.length > 2 && (
        <nav aria-label={contentsLabel} className="rounded-xl border border-forest-900/10 bg-white/60 p-4">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.25em] text-ember-600">{contentsLabel}</p>
          <ol className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm">
            {mainSections.map((s, i) => (
              <li key={s.title}>
                <a href={`#${slugify(s.title)}`} className="text-forest-700 hover:text-ember-600">
                  <span className="mr-1 text-forest-400">{String(i + 1).padStart(2, "0")}</span>
                  {s.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>
      )}

      {rest.map((s) =>
        s ? (
          <section key={`${s.level}-${s.title}`} className="space-y-3 pt-2">
            {s.level <= 2 ? (
              <h3 id={slugify(s.title)} className="scroll-mt-24 font-display text-2xl font-semibold text-forest-900">
                {s.title}
              </h3>
            ) : (
              <h4 className="font-display text-lg font-semibold text-forest-800">{s.title}</h4>
            )}
            <Paragraphs text={s.text} />
          </section>
        ) : null,
      )}
    </div>
  );
}

export function articleLength(sections: ArticleSection[] | null | undefined) {
  return (sections ?? []).reduce((n, s) => n + s.text.length, 0);
}
