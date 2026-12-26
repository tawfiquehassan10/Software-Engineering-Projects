/* Everything you will want to change lives in this file. */
const CONTENT = {
  // Blank entries are not shown on the site.
  links: {
    GitHub: "https://github.com/tawfiquenoob",
    Email: "",      // "mailto:you@example.com"
    LinkedIn: "",   // "https://www.linkedin.com/in/..."
    YouTube: "",
    CV: ""          // put the PDF in media/ and write "media/cv.pdf"
  },

  // Newest first. `demo` and `code` are optional.
  projects: [
    {
      title: "Two-sided portfolio",
      year: "2026",
      summary: "This site. Two portfolios are stacked on one page, and the sidebar is the seam between them. One number, from 0 to 1, positions the bar and clips both sides, so clicking and dragging share the same code.",
      stack: ["HTML", "CSS", "JavaScript"],
      code: "https://github.com/tawfiquenoob/Software-Engineering-Projects",
      demo: ""
    }
  ],

  focus: [
    ["Language model applications", "Software where a model does part of the job, with ordinary, dependable code around it."],
    ["Retrieval and tools", "Giving models the right documents and actions, and showing where an answer came from."],
    ["Evaluation", "Measuring whether an AI feature works before saying that it does."]
  ],

  // Newest first. Put files in media/. Use ONE of: youtube, video, image.
  //   { title: "Name", year: "2026", note: "What it is", youtube: "VIDEO_ID" }
  //   { title: "Name", year: "2026", note: "What it is", video: "media/x.mp4", poster: "media/x.jpg" }
  //   { title: "Name", year: "2026", note: "What it is", image: "media/x.jpg" }
  work: []
};
