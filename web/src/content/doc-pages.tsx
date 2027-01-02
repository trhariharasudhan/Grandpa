import Link from "next/link";
import type { DocSlug } from "./docs";
import { release, site } from "@/lib/site";
import { Faq } from "./faq";

// The words of every docs page. Commands and paths here were checked against
// Grandpa 1.0.1 on 26 Dec 2026. Keep it to what the public installer does.
type Page = { lead: string; body: React.ReactNode };

export const docPages: Record<DocSlug, Page> = {
  "getting-started": {
    lead: "What Grandpa is, what you need, and the fastest way to your first answer.",
    body: (
      <>
        <p>
          Grandpa is an AI assistant that runs on your own Windows PC. You chat with it in a terminal or in the
          desktop app, in English, Tamil or Thanglish. The AI models run on your computer, so your chats stay there.
        </p>
        <h2>What you need</h2>
        <ul>
          <li>{release.os}.</li>
          <li>8 GB of memory or more (16 GB is better).</li>
          <li>4 to 15 GB of free disk space, depending on the model.</li>
          <li>An internet connection for the first install. After that, chat works offline.</li>
        </ul>
        <h2>Three steps</h2>
        <ol>
          <li>
            <Link href="/docs/install/">Install Grandpa</Link> with the installer or one PowerShell line.
          </li>
          <li>Let setup download the Odin model that fits your PC.</li>
          <li>
            Type <code>grandpa</code> in a terminal, or open <strong>Grandpa</strong> from the Start menu. See{" "}
            <Link href="/docs/first-chat/">Your first chat</Link>.
          </li>
        </ol>
        <h2>Not ready to install?</h2>
        <p>
          <Link href="/chat/">Use Grandpa in your browser</Link>. Sign in, and Odin Mini or Odin Fast runs on your own
          device; your messages are not sent to a server.
        </p>
      </>
    ),
  },
  install: {
    lead: "One installer for the terminal, the desktop app, the voices and the Odin Engine.",
    body: (
      <>
        <h2>With the installer</h2>
        <ol>
          <li>
            Sign in on the <Link href="/download/">download page</Link> and download{" "}
            <code>{release.installerName}</code> (about {release.installerSizeMB} MB).
          </li>
          <li>
            Open it. Grandpa is not code-signed yet, so Windows may say <strong>Windows protected your PC</strong>.
            Click <strong>More info</strong>, then <strong>Run anyway</strong>.
          </li>
          <li>Accept the terms and keep the suggested folder. No administrator rights are needed.</li>
          <li>
            The installer downloads the <strong>Odin Engine</strong> (about 1.8 GB), checks its digital signature, and
            sets it up inside Grandpa&apos;s own folder. Nothing else is installed as a separate program.
          </li>
          <li>Setup then picks and downloads the Odin model for your PC.</li>
        </ol>
        <h2>From PowerShell</h2>
        <p>
          After you sign in on <Link href="/chat/?download=1">Grandpa on the web</Link>, the download panel also shows
          a one-line PowerShell command. It downloads the same installer, checks its SHA-256 checksum, and runs it.
        </p>
        <h2>Where things go</h2>
        <table>
          <tbody>
            <tr><th>Grandpa and the Odin Engine</th><td><code>%LOCALAPPDATA%\Programs\Grandpa</code></td></tr>
            <tr><th>Your chats, memory, notes, settings</th><td><code>%USERPROFILE%\.grandpa</code></td></tr>
            <tr><th>Downloaded models</th><td><code>%USERPROFILE%\.ollama</code> (the engine&apos;s model store)</td></tr>
          </tbody>
        </table>
        <h2>How much it downloads</h2>
        <p>
          The installer itself, the Odin Engine (about 1.8 GB), Grandpa&apos;s voices (0.2 GB) and one model (0.4 to
          4.9 GB). Use Wi-Fi if you can.
        </p>
      </>
    ),
  },
  "first-chat": {
    lead: "Open Grandpa, ask something, and learn the three things worth knowing on day one.",
    body: (
      <>
        <h2>In the terminal</h2>
        <p>
          Open Windows Terminal or PowerShell and type <code>grandpa</code>. Ask anything and press Enter. Use{" "}
          <strong>Alt+Enter</strong> for a new line, and type <code>/</code> to see the commands.
        </p>
        <h2>In the desktop app</h2>
        <p>
          Open <strong>Grandpa</strong> from the Start menu. Type in the box at the bottom, or use one of the
          suggestions. Your chats are saved in the sidebar.
        </p>
        <h2>Three things to know</h2>
        <ul>
          <li>
            <strong>It only chats.</strong> The terminal and the app do not open apps, click, or change files. Ask it
            to open Notepad and it will tell you so.
          </li>
          <li>
            <strong>It can be wrong.</strong> Check important facts, numbers and advice yourself.
          </li>
          <li>
            <strong>It remembers what you tell it to.</strong> Say &ldquo;remember that I prefer short answers&rdquo;.
            See <Link href="/docs/memory/">Memory</Link>.
          </li>
        </ul>
      </>
    ),
  },
  "desktop-app": {
    lead: "A chat window with saved chats, projects, files and memory.",
    body: (
      <>
        <h2>The window</h2>
        <ul>
          <li><strong>New chat</strong> starts fresh. Your chats are listed under Recents; pin the ones you use often.</li>
          <li><strong>Search</strong> finds a chat by what was said in it.</li>
          <li><strong>Projects</strong> group chats and give Grandpa instructions for every chat in the project.</li>
          <li><strong>Skills</strong> are your own reusable instructions, saved as SKILL.md files.</li>
          <li><strong>Memory</strong> lists everything Grandpa remembers. Forget anything with one click.</li>
          <li><strong>Files</strong> lets you look through a folder and attach files to a chat. It never changes them.</li>
        </ul>
        <h2>On each reply</h2>
        <p>
          Copy it, have it read aloud in Grandpa&apos;s own voice, rate it, or ask again. On your own messages you can
          edit and send again. While Grandpa answers, the stop button ends the reply.
        </p>
        <h2>Attachments</h2>
        <p>
          Use the <strong>+</strong> button or drag files onto the window. Text, code, PDF, Word, PowerPoint and Excel
          files can be read. Files with hidden tricks inside are refused.
        </p>
        <h2>Models</h2>
        <p>
          The model name next to the send button opens the model list. Picking one switches the model the engine
          really uses for your next message.
        </p>
        <h2>Settings</h2>
        <p>
          Your name, theme and text size, notifications, privacy controls, exporting or deleting your chats, and
          keyboard shortcuts. Press <strong>Ctrl+K</strong> for the command palette.
        </p>
      </>
    ),
  },
  commands: {
    lead: "You can just talk to Grandpa in plain words. Commands are shortcuts: they start with a slash, work instantly, and do not need the model to think. Type / to see the list.",
    body: (
      <>
        <p>
          A command runs straight away and gives the same answer every time, so use one when you want a fixed result
          (a list, a setting, a check). For anything else, just ask in English, Tamil or Thanglish. Words in{" "}
          <code>&lt;angle brackets&gt;</code> are yours to fill in, for example <code>/memory search phone</code>.
        </p>
        <h2>Chat and models</h2>
        <table>
          <thead>
            <tr><th>Command</th><th>What it is for</th><th>Use it when</th></tr>
          </thead>
          <tbody>
            <tr><td><code>/help</code></td><td>Opens the command center: every command, grouped</td><td>You forgot a command</td></tr>
            <tr><td><code>/model</code></td><td>Shows the Odin model in use; <code>/model mini</code>, <code>/model fast</code>, <code>/model brain</code> switch</td><td>Replies are slow (go smaller) or too simple (go bigger)</td></tr>
            <tr><td><code>/history</code></td><td>Shows what was said in this session</td><td>You want to scroll back to an earlier answer</td></tr>
            <tr><td><code>/compact</code></td><td>Keeps only the last 8 messages in mind and drops older ones, so a long chat stays fast</td><td>A long chat gets slow or starts to drift</td></tr>
            <tr><td><code>/clear</code></td><td>Clears the screen and starts a fresh conversation</td><td>You change topic completely</td></tr>
            <tr><td><code>/exit</code>, <code>/quit</code></td><td>Leaves Grandpa</td><td>You are done</td></tr>
          </tbody>
        </table>
        <h2>Memory, reminders and notes</h2>
        <table>
          <thead>
            <tr><th>Command</th><th>What it is for</th><th>Use it when</th></tr>
          </thead>
          <tbody>
            <tr><td><code>/memory list</code></td><td>The latest things Grandpa remembers about you</td><td>You want to see what it knows</td></tr>
            <tr><td><code>/memory all</code></td><td>Everything it remembers</td><td>You are cleaning up</td></tr>
            <tr><td><code>/memory search &lt;words&gt;</code></td><td>Finds memories with those words</td><td>You want to check one fact</td></tr>
            <tr><td><code>/memory forget &lt;words or id&gt;</code></td><td>Deletes a memory from your PC (asks first)</td><td>Something is wrong or private</td></tr>
            <tr><td><code>/reminders list</code></td><td>Reminders still to come; <code>all</code> includes finished ones</td><td>You set a reminder by asking (&ldquo;remind me at 6 to call amma&rdquo;) and want to check it</td></tr>
            <tr><td><code>/reminders cancel &lt;id&gt;</code></td><td>Cancels one reminder; the id is in the list</td><td>Plans changed</td></tr>
            <tr><td><code>/notes list</code>, <code>recent</code></td><td>Your notes, or the latest ones</td><td>You want to see what you saved</td></tr>
            <tr><td><code>/notes create &lt;name&gt;</code>, <code>append &lt;name&gt; &lt;text&gt;</code></td><td>Starts a note, or adds a line to one</td><td>Quick shopping list, ideas, to-dos</td></tr>
            <tr><td><code>/notes search &lt;words&gt;</code>, <code>open &lt;name&gt;</code></td><td>Finds a note, or shows it in full</td><td>You need something you wrote earlier</td></tr>
            <tr><td><code>/notes rename &lt;old&gt; to &lt;new&gt;</code></td><td>Renames a note</td><td>The name no longer fits</td></tr>
            <tr><td><code>/notes pin</code>, <code>unpin</code>, <code>archive</code>, <code>restore</code>, <code>delete &lt;name&gt;</code></td><td>Keeps a note on top, hides it, brings it back, or deletes it (delete asks first)</td><td>Tidying up</td></tr>
          </tbody>
        </table>
        <h2>Search and files</h2>
        <table>
          <thead>
            <tr><th>Command</th><th>What it is for</th><th>Use it when</th></tr>
          </thead>
          <tbody>
            <tr><td><code>/search web &lt;question&gt;</code></td><td>Searches the internet and answers with sources</td><td>The answer depends on today (prices, news, versions)</td></tr>
            <tr><td><code>/search news</code>, <code>recent</code>, <code>official &lt;question&gt;</code></td><td>Only news, only recent pages, or only official sites</td><td>You want a narrower search</td></tr>
            <tr><td><code>/search sources</code></td><td>Shows the links behind the last answer</td><td>You want to check where an answer came from</td></tr>
            <tr><td><code>/search clear-cache</code></td><td>Forgets saved search results</td><td>Results look out of date</td></tr>
            <tr><td><code>/files search &lt;words&gt;</code>, <code>/files recent</code></td><td>Finds files on your PC and shows what is inside; read-only, nothing is changed</td><td>You can&apos;t remember where a file is</td></tr>
          </tbody>
        </table>
        <h2>Checking and settings</h2>
        <table>
          <thead>
            <tr><th>Command</th><th>What it is for</th><th>Use it when</th></tr>
          </thead>
          <tbody>
            <tr><td><code>/status</code></td><td>Model, engine and session at a glance</td><td>Quick check that all is well</td></tr>
            <tr><td><code>/doctor</code></td><td>A full readiness check with a fix for each problem</td><td>Something does not work: run this first</td></tr>
            <tr><td><code>/engine</code></td><td>Is the Odin Engine (the part that runs the models) up?</td><td>Grandpa says it cannot reach the model</td></tr>
            <tr><td><code>/voice status</code></td><td>Is the voice ready, and which voice</td><td>The app does not read replies aloud</td></tr>
            <tr><td><code>/settings</code>, <code>/config</code></td><td>Settings and where they are saved</td><td>You want to change how Grandpa behaves</td></tr>
            <tr><td><code>/permissions</code></td><td>What Grandpa is and is not allowed to do</td><td>You want to see the safety rules</td></tr>
            <tr><td><code>/profile</code>, <code>/profile edit</code>, <code>/profile reset</code></td><td>The name and details Grandpa uses for you</td><td>It calls you the wrong name</td></tr>
            <tr><td><code>/whoami</code></td><td>Your local identity and the mode Grandpa is in</td><td>Checking which profile is active</td></tr>
          </tbody>
        </table>
        <h2>Not in the terminal yet</h2>
        <p>
          <code>/gmail</code> and <code>/calendar</code> need your own Google sign-in set up first, so they are not in
          the menu. Commands that work your PC (opening apps, the browser, your downloads folder) belong to Grandpa
          Spider, which is still being tested, so the terminal and the app tell you so instead of running them.
        </p>
        <h2>From any terminal</h2>
        <pre>
          <code>{`grandpa            chat
grandpa app        open the desktop app
grandpa doctor     check that everything works
grandpa model list see the Odin models
grandpa setup      run first-time setup again`}</code>
        </pre>
      </>
    ),
  },
  models: {
    lead: "Bigger models answer better; smaller ones answer faster. Setup picks for you, and you can switch any time.",
    body: (
      <>
        <p>
          Grandpa has three Odin models. Setup checks your memory and graphics card and picks one: under 12 GB of
          memory gets Odin Mini, under 24 GB gets Odin Fast, more gets Odin Brain. With a
          graphics card, its memory decides instead: 8 GB or more gets Odin Brain, 4 GB or more gets Odin Fast, less
          gets Odin Mini.
        </p>
        <h2>Switch</h2>
        <p>
          In the terminal: <code>/model fast</code> (or <code>mini</code>, <code>brain</code>). In the app: click the
          model name next to the send button. A model you have not downloaded yet is downloaded first.
        </p>
        <p>
          Details and measured speeds for each model: <Link href="/models/">Odin models</Link>.
        </p>
      </>
    ),
  },
  memory: {
    lead: "Grandpa remembers what you ask it to, on your PC, and shows you all of it.",
    body: (
      <>
        <h2>Add</h2>
        <p>
          Say &ldquo;remember that my favourite colour is teal&rdquo;, or type a note on the app&apos;s Memory page.
        </p>
        <h2>See</h2>
        <p>
          Ask &ldquo;what do you remember about me?&rdquo;, open <strong>Memory</strong> in the app, or type{" "}
          <code>/memory list</code>.
        </p>
        <h2>Forget</h2>
        <p>
          Click the bin next to a memory in the app, say &ldquo;forget my favourite colour&rdquo;, or type{" "}
          <code>/memory forget colour</code>. Forgotten memories are deleted from your PC.
        </p>
        <p>Memory is stored in <code>%USERPROFILE%\.grandpa</code> and never sent to us.</p>
      </>
    ),
  },
  voice: {
    lead: "Grandpa's own voice reads replies aloud. Talking by microphone is in beta.",
    body: (
      <>
        <h2>Replies read aloud</h2>
        <p>
          In the app, the speaker button under a reply reads it in Grandpa&apos;s own voice, made on your PC in
          English or Tamil. The voices are downloaded during setup (about 0.2 GB).
        </p>
        <h2>Talking by microphone (beta)</h2>
        <p>
          The microphone button in the app turns your speech into text on your PC. It works best in a quiet room.
          Tamil speech recognition is less accurate than English for now.
        </p>
        <h2>Not in this release</h2>
        <p>
          The &ldquo;Hey Grandpa&rdquo; wake word and hands-free control belong to Grandpa Spider, which is in testing
          and not in the installer.
        </p>
      </>
    ),
  },
  "reminders-notes": {
    lead: "Reminders and notes live on your PC.",
    body: (
      <>
        <h2>Reminders</h2>
        <p>
          Say &ldquo;remind me at 6 to call amma&rdquo; or &ldquo;remind me in 20 minutes to drink water&rdquo;.
          Grandpa saves it and tells you when it is due, even when the app is closed, as long as the PC is on. List them with{" "}
          <code>/reminders list</code>; cancel one with <code>/reminders cancel &lt;id&gt;</code>.
        </p>
        <h2>Notes</h2>
        <p>
          <code>/notes create shopping</code>, <code>/notes append shopping milk</code>, <code>/notes search milk</code>.
          Notes are plain files in your Grandpa folder.
        </p>
      </>
    ),
  },
  "web-search": {
    lead: "Ask Grandpa to search and it answers with its sources. It only searches when you ask.",
    body: (
      <>
        <p>
          Say &ldquo;search the web for today&apos;s Chennai weather&rdquo;, or type{" "}
          <code>/search news cricket score</code>. Grandpa sends your search words to a web search service, reads the
          results and answers with links to them.
        </p>
        <p>
          Ordinary chats are never searched. A search sends only the search words, not your chat or memory.
        </p>
      </>
    ),
  },
  troubleshooting: {
    lead: "The problems people hit most, and the fix for each.",
    body: (
      <>
        <h3>&ldquo;Windows protected your PC&rdquo;</h3>
        <p>Grandpa is not code-signed yet. Click <strong>More info</strong>, then <strong>Run anyway</strong>.</p>
        <h3>Smart App Control blocked Grandpa</h3>
        <p>
          This Windows 11 protection can block apps that are not code-signed, and it has no &ldquo;Run anyway&rdquo;
          button. If it blocks Grandpa, the Windows app cannot run on that PC until Grandpa is code-signed. We do not ask
          you to turn the protection off; <Link href="/chat/">Grandpa on the web</Link> needs no install.
        </p>
        <h3>&ldquo;Odin Engine is not running&rdquo;</h3>
        <p>
          Run <code>grandpa doctor</code> in a terminal. It says what is wrong and how to fix it.
        </p>
        <h3>The model download stopped</h3>
        <p>Run <code>grandpa setup</code> to pick up where it stopped.</p>
        <h3>Replies are slow</h3>
        <p>
          On a laptop without a graphics card, Odin Fast writes about 7 tokens (word pieces) a second and Odin Brain about 4. Switch to a
          smaller model with <code>/model mini</code> or <code>/model fast</code>, and close heavy apps. The first reply
          after starting takes longer while the model loads.
        </p>
        <h3>Not enough disk space</h3>
        <p>Odin Mini needs about 4 GB free in all, Odin Fast 8 GB, Odin Brain 15 GB.</p>
        <h3>Tamil answers are weak</h3>
        <p>Odin Mini&apos;s Tamil is basic. Use Odin Fast for Tamil and Thanglish.</p>
        <h3>Still stuck</h3>
        <p>
          <a href={site.newIssue}>Open an issue on GitHub</a> with what you did, what you saw, and the output of{" "}
          <code>grandpa doctor</code>.
        </p>
      </>
    ),
  },
  faq: {
    lead: "Short answers to the questions we hear most.",
    body: <Faq />,
  },
  uninstall: {
    lead: "Updating keeps your data. Uninstalling asks before it deletes anything of yours.",
    body: (
      <>
        <h2>Update</h2>
        <p>
          Run the newer installer over the old one. Your chats, memory and models stay.
        </p>
        <h2>Uninstall</h2>
        <p>
          Settings &rsaquo; Apps &rsaquo; Installed apps &rsaquo; Grandpa &rsaquo; Uninstall. This removes Grandpa and
          the Odin Engine. Your chats and memory in <code>%USERPROFILE%\.grandpa</code> are kept unless you choose to
          delete them; downloaded models in <code>%USERPROFILE%\.ollama</code> are kept too.
        </p>
      </>
    ),
  },
  architecture: {
    lead: "How the pieces fit, in one page.",
    body: (
      <>
        <table>
          <tbody>
            <tr><th>Front ends</th><td>The terminal chat and the desktop app (a native window). Both only chat.</td></tr>
            <tr><th>Grandpa Core</th><td>Python. Understands the request, adds your memory and project instructions, picks the model, runs searches you ask for, and checks every answer before showing it.</td></tr>
            <tr><th>Odin Engine</th><td>Runs the Odin models on your CPU or graphics card, locally.</td></tr>
            <tr><th>Odin models</th><td>Open models set up for Grandpa. See <Link href="/models/">Odin models</Link>.</td></tr>
            <tr><th>Voice</th><td>Speech-to-text and Grandpa&apos;s own voices, both on your PC.</td></tr>
            <tr><th>Storage</th><td>Chats, memory, notes and settings in <code>%USERPROFILE%\.grandpa</code>.</td></tr>
          </tbody>
        </table>
        <h2>Safety by design</h2>
        <p>
          Anything that changes the PC goes through one action layer with a risk level for every action. In the
          public release, that layer refuses every PC action from the terminal and the app. See{" "}
          <Link href="/security/">Security</Link>.
        </p>
      </>
    ),
  },
};
