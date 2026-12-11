// "Bản vẽ chú thích" kiểu sách thiên nhiên: mỗi chấm đặt trên một đặc điểm của con vật.
//
// Toạ độ tính theo pixel của ẢNH GỐC (width × height bên dưới), nên dù ảnh bị co giãn hay cắt
// trên màn hình, chấm vẫn nằm đúng chỗ. Cách thêm loài mới:
//   1. Chọn một ảnh CC trên iNaturalist (trang loài -> Hình ảnh -> bấm vào ảnh).
//   2. Mở ảnh cỡ "large", đo toạ độ đặc điểm (Paint/Photoshop hiển thị toạ độ con trỏ).
//   3. Thêm một mục vào PLATES với slug của loài. Ghi rõ tác giả + giấy phép.

export type Localized = { vi: string; en: string };

export type PlatePoint = {
  x: number; // vị trí chấm trên ảnh gốc
  y: number;
  labelX: number; // vị trí nhãn chú thích
  labelY: number;
  anchor: "start" | "end"; // nhãn nằm bên phải (start) hay bên trái (end) điểm labelX
  title: Localized;
  text: Localized;
};

export type Plate = {
  // Cỡ chữ nhãn tính theo đơn vị của ảnh gốc. Ảnh hiển thị nhỏ hơn kích thước gốc
  // (ví dụ ảnh 1200 px nằm trong cột 700 px) thì cần số lớn hơn để chữ vẫn đọc được.
  labelScale?: number;
  image: {
    src: string;
    width: number;
    height: number;
    photographer: string;
    license: string;
    sourceUrl: string;
  };
  points: PlatePoint[];
};

// Ảnh bìa trang chủ: rắn sữa (milk snake), ảnh do người dùng chọn.
// Pexels License: dùng miễn phí, không bắt buộc ghi công, nhưng vẫn ghi tên tác giả.
export const COVER_PLATE: Plate = {
  labelScale: 1.7,
  image: {
    src: "https://images.pexels.com/photos/27815322/pexels-photo-27815322.jpeg?auto=compress&cs=tinysrgb&w=1600",
    width: 1200, // toạ độ chấm đo trên bản 1200 x 857 (cùng tỉ lệ với ảnh gốc 2908 x 2077)
    height: 857,
    photographer: "Dmitry Kharitonov",
    license: "Pexels",
    sourceUrl: "https://www.pexels.com/photo/27815322/",
  },
  points: [
    {
      x: 562,
      y: 392,
      labelX: 470,
      labelY: 250,
      anchor: "end",
      title: { vi: "Đầu lốm đốm", en: "Mottled head" },
      text: { vi: "Vảy xám pha đen, khác hẳn thân", en: "Grey-and-black scales, unlike the body" },
    },
    {
      x: 556,
      y: 448,
      labelX: 470,
      labelY: 580,
      anchor: "end",
      title: { vi: "Đồng tử tròn", en: "Round pupils" },
      text: { vi: "Hoạt động nhiều lúc chạng vạng, ban đêm", en: "Most active at dusk and at night" },
    },
    {
      x: 691,
      y: 330,
      labelX: 640,
      labelY: 140,
      anchor: "start",
      title: { vi: "Khoang đỏ viền đen", en: "Black-edged red bands" },
      text: { vi: "Bắt chước màu rắn san hô có nọc độc", en: "Mimics the venomous coral snake" },
    },
    {
      x: 842,
      y: 370,
      labelX: 905,
      labelY: 255,
      anchor: "start",
      title: { vi: "Khoang xám trắng", en: "Pale grey bands" },
      text: { vi: "Vảy trơn, bóng", en: "Smooth, glossy scales" },
    },
  ],
};

export const PLATES: Record<string, Plate> = {
  "pygathrix-nemaeus": {
    labelScale: 1.3,
    image: {
      // iNaturalist photo 259779596 · CC BY-NC · billyschofield
      src: "https://inaturalist-open-data.s3.amazonaws.com/photos/259779596/large.jpg",
      width: 1024,
      height: 576,
      photographer: "billyschofield",
      license: "CC BY-NC",
      sourceUrl: "https://www.inaturalist.org/photos/259779596",
    },
    points: [
      {
        x: 394,
        y: 207,
        labelX: 24,
        labelY: 80,
        anchor: "start",
        title: { vi: "Khuôn mặt vàng cam", en: "Golden-orange face" },
        text: { vi: "Da mặt trần, không lông", en: "Bare, hairless skin" },
      },
      {
        x: 343,
        y: 236,
        labelX: 24,
        labelY: 190,
        anchor: "start",
        title: { vi: "Râu má trắng", en: "White whiskers" },
        text: { vi: "Viền quanh khuôn mặt", en: "A ruff framing the face" },
      },
      {
        x: 307,
        y: 346,
        labelX: 24,
        labelY: 300,
        anchor: "start",
        title: { vi: "Cẳng tay trắng", en: "White forearms" },
        text: { vi: "Như đeo găng tay dài", en: "Like long white gloves" },
      },
      {
        x: 298,
        y: 397,
        labelX: 24,
        labelY: 420,
        anchor: "start",
        title: { vi: "Cẳng chân đỏ nâu", en: "Maroon shanks" },
        text: { vi: "Nguồn gốc tên “chân đỏ”", en: "Hence the name “red-shanked”" },
      },
      {
        x: 474,
        y: 300,
        labelX: 560,
        labelY: 500,
        anchor: "start",
        title: { vi: "Bộ lông xám lốm đốm", en: "Grizzled grey coat" },
        text: { vi: "Ngụy trang giữa tán rừng", en: "Camouflage in the canopy" },
      },
    ],
  },
};
