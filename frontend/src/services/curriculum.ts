import type { DifficultyLevel, SkillAllocation } from "@/types";

export const GRADE_OPTIONS = [
  "Grade 1",
  "Grade 2",
  "Grade 3",
  "Grade 4",
  "Grade 5",
  "Grade 6",
  "Grade 7",
  "Grade 8",
  "Grade 9",
  "Grade 10",
  "Grade 11",
  "Grade 12",
] as const;

export const SUBJECT_OPTIONS = [
  "Mathematics",
  "English Language Arts",
  "Science",
  "Social Studies",
  "Reading Comprehension",
  "Computer Science",
] as const;

export function getDefaultAcademicYear(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth(); // 0 = Jan
  return month >= 5 ? `${year}-${year + 1}` : `${year - 1}-${year}`;
}

export function getAcademicYearOptions(): string[] {
  const baseYear = new Date().getFullYear();
  return [
    `${baseYear - 1}-${baseYear}`,
    `${baseYear}-${baseYear + 1}`,
    `${baseYear + 1}-${baseYear + 2}`,
  ];
}

/** Standard curriculum skill options used purely for dropdown selection. */
export const SKILLS_BY_SUBJECT: Record<string, string[]> = {
  Mathematics: [
    "Number sense & place value",
    "Addition & subtraction fluency",
    "Multiplication & division",
    "Fractions & decimals",
    "Ratios & proportions",
    "Algebraic expressions",
    "Linear equations",
    "Geometry & shapes",
    "Measurement & area",
    "Word problems & reasoning",
    "Data reading & graphs",
  ],
  "English Language Arts": [
    "Main idea & key details",
    "Vocabulary in context",
    "Sentence structure",
    "Grammar & punctuation",
    "Reading inference",
    "Evidence-based writing",
    "Summarizing passages",
    "Author's purpose",
  ],
  Science: [
    "Scientific observation",
    "Data tables & charts",
    "Cause & effect reasoning",
    "States of matter",
    "Energy & motion",
    "Life cycles & ecosystems",
    "Earth systems",
    "Experimental design",
  ],
  "Social Studies": [
    "Map & geography skills",
    "Timeline & sequence",
    "Primary source reading",
    "Civics & community",
    "Historical cause & effect",
    "Economic concepts",
  ],
  "Reading Comprehension": [
    "Literal comprehension",
    "Making inferences",
    "Character motivation",
    "Sequence of events",
    "Context clues",
    "Compare & contrast",
    "Identifying theme",
  ],
  "Computer Science": [
    "Logical sequencing",
    "Patterns & decomposition",
    "Basic algorithms",
    "Conditionals & loops",
    "Data representation",
    "Debugging mindset",
  ],
};

export const FIVE_TIER_DIFFICULTY_OPTIONS: Array<{
  value: DifficultyLevel;
  label: string;
  description: string;
}> = [
  { value: "very_easy", label: "Very Easy", description: "Direct recall and warm-up checks." },
  { value: "easy", label: "Easy", description: "Core understanding and basic steps." },
  { value: "medium", label: "Medium", description: "Balanced grade-level application." },
  { value: "hard", label: "Hard", description: "Multi-step reasoning and analysis." },
  { value: "very_hard", label: "Very Hard", description: "Higher-order challenge problems." },
];

export const DIFFICULTY_OPTIONS: Array<{
  value: DifficultyLevel;
  label: string;
  description: string;
}> = [
  {
    value: "foundational",
    label: "Foundational",
    description: "Focuses on core understanding and confidence building.",
  },
  {
    value: "balanced",
    label: "Balanced",
    description: "Mix of core checks and everyday application questions.",
  },
  {
    value: "challenging",
    label: "Challenging",
    description: "Includes deeper reasoning and multi-step problems.",
  },
];

export const ALL_DIFFICULTY_OPTIONS = [
  ...FIVE_TIER_DIFFICULTY_OPTIONS,
  ...DIFFICULTY_OPTIONS,
];

/** Distribute total questions evenly across selected skills. */
export function buildSkillAllocations(
  skills: string[],
  totalQuestions: number
): SkillAllocation[] {
  if (skills.length === 0 || totalQuestions <= 0) return [];
  const base = Math.floor(totalQuestions / skills.length);
  const remainder = totalQuestions % skills.length;

  return skills.map((skill, index) => ({
    skill,
    questionCount: base + (index < remainder ? 1 : 0),
  }));
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}