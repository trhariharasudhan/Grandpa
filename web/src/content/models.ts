// Odin model facts. Every number here was read from the engine on 26 Dec 2026
// (`/api/show`, `/api/tags`) or measured on the test laptop. Change them only
// from a new measurement; leave a field out rather than guess.

export type OdinModel = {
  id: "odin-mini" | "odin-fast" | "odin-brain";
  name: string;
  tagline: string;
  role: string;
  parameters: string;
  architecture: string;
  quantization: string;
  format: string;
  diskGB: number;
  contextWindow: string;
  speed: { tokensPerSecond: number; firstStartSeconds: number };
  hardware: { ram: string; cpu: string; disk: string };
  goodFor: string;
  languages: string[];
  license: string;
  baseModelNote: string;
  limitations: string[];
  pickedWhen: string;
  inBrowser: boolean;
};

export const testLaptop =
  "AMD Ryzen 5 7520U, 16 GB RAM, no graphics card, Windows 11, December 2026";

export const models: OdinModel[] = [
  {
    id: "odin-mini",
    name: "Odin Mini",
    tagline: "Quick answers on a small PC.",
    role: "Lite",
    parameters: "0.49 billion",
    architecture: "Decoder-only transformer",
    quantization: "Q4_K_M (4-bit)",
    format: "GGUF, run by the Odin Engine",
    diskGB: 0.37,
    contextWindow: "Engine default",
    speed: { tokensPerSecond: 34, firstStartSeconds: 3 },
    hardware: { ram: "8 GB", cpu: "4 cores, 2018 or newer", disk: "4 GB free" },
    goodFor: "Quick chat and short answers.",
    languages: ["English", "Thanglish (basic)", "Tamil (basic)"],
    license: "Apache 2.0 (base model)",
    baseModelNote:
      "An open model, set up for Grandpa with its own instructions and answer examples.",
    limitations: [
      "Tamil answers are short and sometimes wrong. Use Odin Fast for Tamil.",
      "Not good at long documents or code.",
      "Can state wrong facts with confidence. Check anything important.",
    ],
    pickedWhen: "Setup picks it on PCs with less than 12 GB of memory, or a graphics card with less than 4 GB.",
    inBrowser: true,
  },
  {
    id: "odin-fast",
    name: "Odin Fast",
    tagline: "The everyday model for most laptops.",
    role: "Recommended",
    parameters: "4.0 billion",
    architecture: "Decoder-only transformer",
    quantization: "Q4_K_M (4-bit)",
    format: "GGUF, run by the Odin Engine",
    diskGB: 2.33,
    contextWindow: "8,192 tokens",
    speed: { tokensPerSecond: 7, firstStartSeconds: 10 },
    hardware: { ram: "16 GB", cpu: "Ryzen 5 / Core i5, 2020 or newer", disk: "8 GB free" },
    goodFor: "Everyday chat, voice, Thanglish and Tamil.",
    languages: ["English", "Thanglish", "Tamil"],
    license: "Apache 2.0 (base model)",
    baseModelNote:
      "An open model, set up for Grandpa with its own instructions, tools and memory.",
    limitations: [
      "About 7 tokens (word pieces) a second on a laptop without a graphics card: roughly reading speed.",
      "Can state wrong facts with confidence. Check anything important.",
    ],
    pickedWhen: "Setup picks it on PCs with 12 to 24 GB of memory, or a graphics card with 4 GB or more.",
    inBrowser: true,
  },
  {
    id: "odin-brain",
    name: "Odin Brain",
    tagline: "Longer, more careful answers.",
    role: "Best answers",
    parameters: "8.2 billion",
    architecture: "Decoder-only transformer",
    quantization: "Q4_K_M (4-bit)",
    format: "GGUF, run by the Odin Engine",
    diskGB: 4.87,
    contextWindow: "8,192 tokens",
    speed: { tokensPerSecond: 4, firstStartSeconds: 18 },
    hardware: { ram: "32 GB, or a graphics card with 8 GB+", cpu: "Ryzen 7 / Core i7 or better", disk: "15 GB free" },
    goodFor: "Long answers, coding and documents.",
    languages: ["English", "Thanglish", "Tamil"],
    license: "Apache 2.0 (base model)",
    baseModelNote:
      "An open model, set up for Grandpa with its own instructions, tools and memory.",
    limitations: [
      "Slow on laptops without a graphics card (about 4 tokens a second).",
      "Needs a lot of memory; close other heavy apps.",
    ],
    pickedWhen: "Setup picks it on PCs with 24 GB of memory or more, or a graphics card with 8 GB or more.",
    inBrowser: false,
  },
];

// Quality test, 24 Dec 2026, test laptop on battery, temperature 0, 8K context.
export const qualityTest = {
  date: "24 December 2026",
  rows: [
    { task: "Maths word problems (50 from GSM8K)", grandpa: "48 right", plain: "47 right" },
    { task: "Meaning of a Thanglish or Tamil request (20 of Grandpa's own)", grandpa: "19 right", plain: "17 right" },
    { task: "Time to answer all 70", grandpa: "12.5 min", plain: "19.7 min" },
  ],
  note:
    "Odin Fast against the same open model without Grandpa's setup. Small test sets: treat one or two questions of difference as close.",
};

export function getModel(id: string) {
  return models.find((m) => m.id === id);
}
