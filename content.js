/* Everything you will want to change lives in this file. Lorem ipsum is filler. */
const LOREM = [
  "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.",
  "Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
  "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur.",
  "Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum."
];

const CONTENT = {
  // Blank entries are not shown.
  links: {
    LinkedIn: "https://www.linkedin.com/",   // TODO: your profile address
    GitHub: "https://github.com/tawfiquenoob",
    Email: "",                               // "mailto:you@example.com"
    CV: ""                                   // put the PDF in media/ and write "media/cv.pdf"
  },
  photo: "",                                 // "media/photo.jpg"

  software: {
    role: "Software engineer, working towards AI engineering",
    intro: [LOREM[0] + " " + LOREM[1], LOREM[2]],
    facts: [
      ["Education", "Lorem ipsum dolor", "Sit amet, consectetur"],
      ["Focus", "Adipiscing elit", "Sed do eiusmod tempor"],
      ["Based in", "Incididunt ut labore", ""]
    ],
    about: [LOREM[1] + " " + LOREM[3], LOREM[0] + " " + LOREM[2]],
    workTitle: "Projects",
    workIntro: "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor.",
    // sections: [heading, text]. demo and code are optional addresses.
    work: [1, 2, 3, 4, 5, 6].map(n => ({
      title: `Project ${n}`,
      kind: "Lorem ipsum",
      sections: [
        ["The problem", LOREM[n % 4]],
        ["What I built", LOREM[(n + 1) % 4] + " " + LOREM[(n + 2) % 4]]
      ],
      tags: ["Lorem", "Ipsum", "Dolor"],
      demo: "", code: ""
    }))
  },

  studio: {
    role: "Video and graphics",
    intro: [LOREM[2] + " " + LOREM[0], LOREM[1]],
    facts: [
      ["Makes", "Lorem ipsum dolor", "Sit amet, consectetur"],
      ["Tools", "Adipiscing elit", "Sed do eiusmod tempor"],
      ["Based in", "Incididunt ut labore", ""]
    ],
    about: [LOREM[3] + " " + LOREM[1], LOREM[2]],
    workTitle: "Work",
    workIntro: "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor.",
    // Give an entry ONE of: youtube: "VIDEO_ID", video: "media/x.mp4", image: "media/x.jpg".
    // thumb: "media/x.jpg" is the still shown on the card (not needed with image).
    work: ["Video 1", "Video 2", "Video 3", "Graphic 1", "Graphic 2", "Graphic 3"].map((title, i) => ({
      title,
      kind: i < 3 ? "Video" : "Graphics",
      sections: [["About this piece", LOREM[i % 4]]],
      tags: ["Lorem", "Ipsum"]
    }))
  }
};
