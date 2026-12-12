// Dải tiêu đề nền xanh rừng ở đầu mỗi trang: navbar trong suốt nằm trên nền tối nên luôn đọc rõ.
export function PageBand({
  title,
  intro,
  background,
  overlay,
  children,
}: {
  title: string;
  intro?: string;
  background?: React.ReactNode;
  overlay?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <section className="relative overflow-hidden bg-forest-950 pb-10 pt-28 text-white">
      {background}
      <div className="relative z-10 mx-auto max-w-6xl px-6">
        <h1 className="font-display text-4xl font-semibold sm:text-5xl">{title}</h1>
        {intro && <p className="mt-3 max-w-2xl text-forest-200">{intro}</p>}
        {children}
      </div>
      {overlay}
    </section>
  );
}
