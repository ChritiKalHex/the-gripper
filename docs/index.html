<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>The Gripper</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@300;400;500&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #f3f5f8;
    --card: #ffffff;
    --ink: #13213a;
    --body: #3b4658;
    --muted: #7a8598;
    --line: #dde2ea;
    --accent: #2a9d8f;      /* teal */
    --accent-soft: #e3f3f1;
    --accent2: #e76f51;     /* coral */
    --dark: #13213a;
    --head: "Space Grotesk", system-ui, sans-serif;
    --sans: "Inter", system-ui, sans-serif;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.65; }
  a { color: inherit; text-decoration: none; }
  img { display: block; max-width: 100%; }

  /* ---------- Placeholders (remove once real content is in) ---------- */
  .ph-img { background: linear-gradient(135deg, #e4e9f0, #d6dde8); border-radius: 14px; width: 100%; position: relative; }
  .ph-img::after { content: ""; position: absolute; inset: 0; margin: auto; width: 34px; height: 34px; border-radius: 50%; border: 2px dashed #b4bfcf; }
  .ph-text { color: #a6b0bf; }

  /* ---------- Nav (dark bar, pill links) ---------- */
  header { position: sticky; top: 0; z-index: 10; background: var(--dark); }
  .nav { max-width: 1120px; margin: 0 auto; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }
  .brand { font-family: var(--head); font-weight: 700; font-size: 18px; color: #fff; display: flex; align-items: center; gap: 10px; }
  .brand .dot { width: 12px; height: 12px; border-radius: 3px; background: var(--accent); transform: rotate(45deg); }
  .nav ul { list-style: none; display: flex; gap: 4px; flex-wrap: wrap; }
  .nav ul a { font-size: 14px; color: #c6cfdc; padding: 7px 14px; border-radius: 999px; transition: background .2s, color .2s; }
  .nav ul a:hover { color: #fff; background: rgba(255,255,255,.08); }
  .nav ul a.active { background: var(--accent); color: #fff; }

  /* ---------- Layout ---------- */
  .page { display: none; padding: 64px 24px 110px; }
  .page.active { display: block; animation: rise .5s ease; }
  @keyframes rise { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: none; } }
  .container { max-width: 1120px; margin: 0 auto; }

  /* Left-aligned page header with a big number */
  .page-head { display: flex; align-items: flex-end; gap: 22px; border-bottom: 2px solid var(--ink); padding-bottom: 18px; margin-bottom: 48px; }
  .page-head .idx { font-family: var(--head); font-size: 64px; font-weight: 700; line-height: .85; color: var(--accent); }
  .page-head h1 { font-family: var(--head); font-size: 38px; line-height: 1.1; }
  .page-head .sub { font-size: 14px; color: var(--muted); margin-top: 4px; }

  h2 { font-family: var(--head); font-size: 26px; margin-bottom: 12px; }
  h3 { font-family: var(--head); font-size: 18px; font-weight: 600; margin-bottom: 6px; }
  p { color: var(--body); margin-bottom: 12px; }
  .tag { display: inline-block; font-size: 12px; font-weight: 500; color: var(--accent); background: var(--accent-soft); padding: 4px 12px; border-radius: 999px; margin-bottom: 14px; }

  .card { background: var(--card); border-radius: 16px; padding: 26px; box-shadow: 0 1px 2px rgba(19,33,58,.05), 0 6px 20px rgba(19,33,58,.05); }

  /* ---------- Home: split hero + bento gallery ---------- */
  .hero { display: grid; grid-template-columns: 1.1fr 1fr; gap: 48px; align-items: center; margin-bottom: 70px; }
  .hero h1 { font-family: var(--head); font-size: 54px; line-height: 1.05; margin-bottom: 18px; }
  .hero .ph-img { aspect-ratio: 4 / 3; }
  .btn { display: inline-block; margin-top: 12px; padding: 11px 22px; border-radius: 10px; background: var(--ink); color: #fff; font-size: 14px; font-weight: 500; }
  .btn.ghost { background: transparent; color: var(--ink); border: 1.5px solid var(--ink); margin-left: 8px; }

  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-bottom: 70px; }
  .stat { border-left: 4px solid var(--accent2); }
  .stat .big { font-family: var(--head); font-size: 32px; font-weight: 700; }

  .bento { display: grid; grid-template-columns: repeat(4, 1fr); grid-auto-rows: 180px; gap: 14px; }
  .bento .ph-img { height: 100%; }
  .bento .tall { grid-row: span 2; }
  .bento .wide { grid-column: span 2; }

  /* ---------- Team: horizontal cards, 2 per row ---------- */
  .team-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }
  .member { display: grid; grid-template-columns: 120px 1fr; gap: 20px; align-items: start; }
  .member .ph-img { aspect-ratio: 1; border-radius: 14px; }
  .member .photo { aspect-ratio: 1; height: auto; }
  .member .role { font-size: 13px; color: var(--accent); font-weight: 500; margin-bottom: 10px; }
  .member .reflection { font-size: 14px; border-top: 1px solid var(--line); padding-top: 10px; }
  @media (min-width: 821px) {
  .team-grid .member:last-child:nth-child(odd) { grid-column: 1 / -1; justify-self: center; width: calc(50% - 10px); }
}

  /* ---------- Design: sticky sidebar + content ---------- */
  .design-layout { display: grid; grid-template-columns: 220px 1fr; gap: 44px; align-items: start; }
  .sidebar { position: sticky; top: 90px; }
  .sidebar .label { font-size: 12px; text-transform: uppercase; letter-spacing: .1em; color: var(--muted); margin-bottom: 10px; }
  .sidebar a { display: block; font-size: 14px; padding: 7px 12px; border-left: 2px solid var(--line); color: var(--body); }
  .sidebar a:hover { border-color: var(--accent); color: var(--accent); }
  .design-section { margin-bottom: 56px; scroll-margin-top: 90px; }
  .diagram { aspect-ratio: 16 / 10; }
  .figure { padding: 14px; margin-bottom: 28px; }
  .figure img { margin: 0 auto; max-height: 720px; }
  .cad { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; align-items: center; margin-top: 18px; background: #fff; }
  .cad.three { grid-template-columns: repeat(3, 1fr); }
  .cad img { margin: 0 auto; }
  .proto-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px; margin-top: 18px; }
  .proto .ph-img { aspect-ratio: 4 / 3; margin-bottom: 14px; }

  /* ---------- Process: horizontal stepper ---------- */
  .stepper { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; position: relative; padding-top: 36px; }
  .stepper::before { content: ""; position: absolute; top: 14px; left: 16px; right: 16px; height: 3px; background: linear-gradient(90deg, var(--accent), var(--accent2)); border-radius: 2px; }
  .step { position: relative; }
  .step .badge { position: absolute; top: -38px; left: 0; width: 32px; height: 32px; border-radius: 50%; background: var(--card); border: 3px solid var(--accent); font-family: var(--head); font-weight: 700; font-size: 13px; display: grid; place-items: center; }
  .step .ph-img { aspect-ratio: 16 / 10; margin-bottom: 16px; }
  .more { font-size: 14px; font-weight: 500; color: var(--accent2); }
  .more::after { content: " ↗"; }
  .timeline { position: relative; display: grid; gap: 24px; padding-left: 56px; }
  .timeline::before { content: ""; position: absolute; top: 8px; bottom: 8px; left: 15px; width: 3px; background: linear-gradient(var(--accent), var(--accent2)); border-radius: 2px; }
  .tl-item { position: relative; }
  .tl-item .badge { position: absolute; top: 22px; left: -56px; width: 32px; height: 32px; border-radius: 50%; background: var(--card); border: 3px solid var(--accent); font-family: var(--head); font-weight: 700; font-size: 13px; display: grid; place-items: center; }
  .tl-item .tag { display: table; }
  .tl-media { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; margin: 16px 0; }
  .tl-media.one { grid-template-columns: 1fr; max-width: 560px; }
  .tl-media .ph-img { aspect-ratio: 16 / 10; }
  .tl-media { align-items: center; }
  .tl-media img, .tl-media video { width: 100%; border-radius: 14px; display: block; }
  .tl-media .slide { border: 1px solid var(--line); }
  .tl-media.three { grid-template-columns: repeat(3, 1fr); }
  .tl-media.three img, .tl-media.three video { aspect-ratio: 3 / 4; object-fit: cover; }
  .photo { width: 100%; height: 100%; object-fit: cover; border-radius: 14px; }
  .photo-grid .photo { aspect-ratio: 1; }
  .hero .hero-photo { aspect-ratio: 1; height: auto; }
  @media (max-width: 820px) { .timeline { padding-left: 44px; } .tl-item .badge { left: -44px; } .tl-media, .tl-media.three { grid-template-columns: 1fr; } }

  /* ---------- Budget ---------- */
  .budget-layout { display: grid; grid-template-columns: 1fr 260px; gap: 22px; align-items: start; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th { background: var(--ink); color: #fff; font-family: var(--head); font-weight: 500; font-size: 13px; text-align: left; padding: 12px 14px; }
  th:first-child { border-radius: 10px 0 0 0; } th:last-child { border-radius: 0 10px 0 0; }
  td { padding: 12px 14px; height: 46px; border-bottom: 1px solid var(--line); }
  tbody tr:nth-child(even) td { background: #f8fafc; }
  .total-card { background: var(--accent); color: #fff; }
  .total-card p, .total-card .ph-text { color: rgba(255,255,255,.75); }
  td a { text-decoration: underline; }
  td:nth-child(n+2) { white-space: nowrap; }
  .deps td:nth-child(n+2) { white-space: normal; }
  .deps td:first-child { overflow-wrap: anywhere; } .deps td, .deps th { padding: 12px 10px; }
  .total-card .big { font-family: var(--head); font-size: 40px; font-weight: 700; }

  /* ---------- Learnings: numbered 2-col cards ---------- */
  .learn-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; margin-top: 26px; }
  .learn { position: relative; padding-top: 52px; }
  .learn .n { position: absolute; top: 20px; left: 26px; font-family: var(--head); font-weight: 700; color: var(--accent2); font-size: 15px; }

  /* ---------- Docs ---------- */
  .doc-list { display: grid; gap: 12px; margin-bottom: 50px; }
  .doc-row { display: flex; justify-content: space-between; align-items: center; padding: 18px 22px; }
  .doc-row .arrow { width: 36px; height: 36px; border-radius: 10px; background: var(--accent-soft); color: var(--accent); display: grid; place-items: center; font-weight: 700; }
  .photo-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
  .photo-grid .ph-img { aspect-ratio: 1; }

  /* ---------- Footer ---------- */
  footer { background: var(--dark); color: #c6cfdc; padding: 44px 24px 22px; border-top: 5px solid var(--accent); }
  .foot { max-width: 1120px; margin: 0 auto; display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 30px; }
  .foot h4 { font-family: var(--head); color: #fff; font-size: 20px; margin-bottom: 6px; }
  .foot .label { font-size: 12px; text-transform: uppercase; letter-spacing: .1em; color: #7f8ba0; margin-bottom: 8px; }
  .foot a { display: block; font-size: 14px; margin-bottom: 4px; }
  .foot a:hover { color: var(--accent); }
  .foot .ph-text { color: #6f7b90; }
  .copy { max-width: 1120px; margin: 34px auto 0; padding-top: 18px; border-top: 1px solid #26355a; font-size: 12px; color: #6f7b90; }

  /* ---------- Responsive ---------- */
  @media (max-width: 820px) {
    .nav { flex-direction: column; gap: 10px; }
    .nav ul { justify-content: center; }
    .hero, .team-grid, .design-layout, .proto-grid, .stepper, .budget-layout, .learn-grid, .stats, .foot { grid-template-columns: 1fr; }
    .sidebar { position: static; }
    .bento { grid-template-columns: repeat(2, 1fr); }
    .photo-grid { grid-template-columns: repeat(2, 1fr); }
    .stepper::before { display: none; }
    .step .badge { position: static; margin-bottom: 12px; }
    .hero h1 { font-size: 40px; }
  }
</style>
</head>
<body>

<header>
  <nav class="nav">
    <a href="#home" class="brand"><span class="dot"></span><span>The Gripper</span></a>
    <ul>
      <li><a href="#home">Home</a></li>
      <li><a href="#team">Team</a></li>
      <li><a href="#design">Design</a></li>
      <li><a href="#process">Process</a></li>
      <li><a href="#budget">Budget</a></li>
      <li><a href="#learnings">Learnings</a></li>
      <li><a href="#docs">Docs</a></li>
    </ul>
  </nav>
</header>

<main>

  <!-- ===================== HOME ===================== -->
  <section class="page" id="home">
    <div class="container">
      <div class="hero">
        <div>
          <span class="tag">PIE Final Project</span>
          <h1>The Gripper</h1>
          <p>The Gripper is a 5-degree-of-freedom robot arm with a claw, designed to mix 
            drinks by carrying a cup between dispensers. Linear actuators drive the shoulder and elbow, 
            a differential drive gives the wrist both pitch and rotation, and a rack-and-pinion 
            claw grips the cup. It's controlled with an Xbox controller and a dashboard, with an e-stop and pause for safety.</p>
          <a href="#design" class="btn">The Design</a><a href="#team" class="btn ghost">The Team</a>
        </div>
        <video class="photo hero-photo" controls muted playsinline preload="none" poster="images/arm-demo.jpg" aria-label="Video of the assembled arm moving its wrist and rotating its base"><source src="images/arm-demo.mp4" type="video/mp4"></video>
      </div>

    <div class="stats">
      <div class="card stat"><div class="big">6</div><p>Motors moving the base, shoulder, elbow, wrist, and claw</p></div>
      <div class="card stat"><div class="big">3</div><p>Onboard computers running the arm and dispensers</p></div>
      <div class="card stat"><div class="big">~$110</div><p>Of class funds spent, plus $369 in team-supplied parts and $436 in borrowed parts</p></div>
    </div>

      <h2>Project Objectives</h2>
      <p>Our main goal for this project was to make a robotic arm capable of doing a task. We decided for this task to be drink making. We wanted the arm to at least have a shoulder and an elbow, as well as a rotating base and wrist, along with a claw. We wanted the arm to be controlled by teleop through some kind of external system, like a controller or a dashboard. We also wanted to make sure the arm was safe to use, by implementing things like emergency stops. Our limits for this project were mainly budget and time, as making a robot arm with the class budget and in only 8 weeks is very difficult.</p>

      <h2 style="margin-top:48px;">Gallery</h2>
      <div class="bento">
        <img class="photo tall wide" src="images/prototype-demo.jpg" alt="Two team members with the working prototype arm">
        <img class="photo" src="images/sketch-linear-actuators.jpg" alt="Early sketch of the arm">
        <img class="photo tall" src="images/prototype-shoulder.jpg" alt="Prototype arm raised at the shoulder">
        <img class="photo" style="object-fit:contain;background:#fff" src="images/early-arm-cad.jpg" alt="Early CAD model of the arm">
        <img class="photo wide" src="images/forearm-closeup.jpg" alt="Forearm with both wrist motors, gearboxes and belts">
        <img class="photo" src="images/claw-mounted.jpg" alt="Claw mounted on the wrist">
        <img class="photo" src="images/base-assembly.jpg" alt="Rotating base and shoulder during assembly">
      </div>
    </div>
  </section>

  <!-- ===================== TEAM ===================== -->
  <section class="page" id="team">
    <div class="container">
      <div class="page-head">
        <div class="idx">01</div>
        <div><h1>Team</h1><div class="sub">Who built The Gripper and what we learned</div></div>
      </div>

      <div class="team-grid">
        <div class="card member">
          <img class="photo" src="images/ellie.jpeg" alt="Ellie Mullen headshot">
          <div>
            <h3>Ellie Mullen</h3>
            <div class="role">Mechanical</div>
            <p class="reflection">I worked on the general mechanical design of the structural arm (boom, rotating base, and elbow) and designed the claw. I learned about CAD, gearing, shaft drive design, torque calculations, methods of actuation, and methods of fabrication. A challenge I definitely faced was time – we came up pretty hard against the deadline, especially in terms of fabrication and assembly. If I could do this project again, I would have a much shorter prototyping window and focus on usable CAD for simulation above all else, as well as early part ordering. Our prototyping window was slightly too wide, which influenced our timeline even with significant work time contributed.</p>
          </div>
        </div>
        <div class="card member">
          <img class="photo" src="images/smaran.jpeg" alt="Smaran headshot">
          <div>
            <h3>Venkata Sai Smaran Vallabhaneni</h3>
            <div class="role">Software</div>
            <p class="reflection">I worked alongside Christ-Ismael on the software that controls the arm firmware and teleop dashboard. I learned more about how to program and manage low-level firmware, stepper motors, ranges of motion, and how mechanical design could end up dictating specifics in the code. A challenge I had to deal with was having to manage PIE work alongside my other commitments, along with my initial confusion with how stepper motors are supposed to work. In the future, if I were to do something similar or plan to do something like this, I would probably modify my schedule (more ideally remove some commitments) to work more on the fewer tasks better, and while I think the final PIE result is acceptable, it could have been better if I actually understood how time worked.</p>
          </div>
        </div>
        <div class="card member">
          <img class="photo" src ="images/christ-ismael.jpg" alt="Christ-Ismael Kone headshot">
          <div>
            <h3>Christ-Ismael Kone</h3>
            <div class="role">Software/Electrical</div>
            <p class="reflection ">I worked on the software that controls the arm’s motors and sensors, the drink machine’s firmware, the controller mapping, and the teleop dashboard. On the physical side of things, I also worked on the electrical wiring and set up the control box, and I lathed metal components used in fabrication. I learned about current draw, writing firmware in C++, proper version control etiquette, working with the Viam infrastructure, and how to properly operate a manual lathe. One of the challenges I faced was that I wasn’t nearly as communicative or proactive as I ought to have been. There were instances where I didn’t speak up when I was unsure or confused about a part of the project because it made me feel inadequate. That’s something that I’ll keep in mind for future projects, and, from now on, I’ll try to not let my own insecurities get in the way of my work.</p>
          </div>
        </div>
        <div class="card member">
          <img class="photo" src="images/ophelia.jpeg">
          <div>
            <h3 class="name">Ophelia Lonzo</h3>
            <div class="role">Software</div>
            <p class="reflection">I worked on a lot of different parts of the project, but most of my time was spent on the software and the website. I learned a lot about mechanical design through helping with fabrication and assembly, and a lot about the importance of planning and candid communication in a large project such as this. I think the biggest challenge we faced in this project was communication. We were very often not on the same page about priorities and timeline, which caused us to have a big time crunch at the end of the project. If I were to do this project again, I would make sure we either lower the scope of the project or make a very concrete timeline for the project and enforce deadlines. </p>
          </div>
        </div>
        <div class="card member">
          <img class="photo" src="images/alex_reflection_pic.jpeg">
          <div>
            <h3 class="name">Alex Pace</h3>
            <div class="role ph-text">Mechanical/Electrical</div>
            <p class="reflection ph-text"> I worked on overall mechanical design, touching a little bit of every system, including larger architecture decisions. Toward the end of the project, my main mechanical contribution became building a three-degree-of-freedom mechanical forearm, as well as guiding me through mechatronic, fabrication, and electrical decisions. As an overarching goal of the project, I hoped to further my knowledge and experience in creating large fabricated assemblies, and I was able to achieve that.  I  learned how to use differential-drive gearboxes to create a large integrated assembly that brings numerous mechanisms into a single driveline output. That output can provide high torque and high precision. I learned how to make informed mechanical decisions rather than guessing at specs by performing in-depth torque calculations for the amount we wanted to lift. and choosing the right components for the job.The biggest challenge I faced throughout this project was understanding the scope and designing for open-endedness. While this turned out to be an interesting challenge, designing for versatility left the components up in the air as we, as a team, struggled to communicate what a final vision for the project would look like. This led to stressful moments when I was unsure of priorities and had to design with limited information, resulting in last-minute decisions. Too, I was challenged during fabrication when we had a major change in the fabrication material that required numerous structural changes throughout the arm, including bracing and extra support. If I were to do this project all again, I'd like a more defined scope and vision for the final product, which would let us iterate continuously toward the goal and maintain A vision-focused, positive team dynamic.
</p>
          </div>
        </div>
        
      </div>
    </div>
  </section>

  <!-- ===================== DESIGN ===================== -->
  <section class="page" id="design">
    <div class="container">
      <div class="page-head">
        <div class="idx">02</div>
        <div><h1>Design</h1><div class="sub">How The Gripper works and why we built it this way</div></div>
      </div>

      <div class="design-layout">
        <aside class="sidebar">
          <div class="label">On this page</div>
          <a href="#design-1">System Design</a>
          <a href="#design-2">Forearm</a>
          <a href="#design-3">Shoulder</a>
          <a href="#design-4">Rotating base</a>
          <a href="#design-5">Claw</a>
          <a href="#design-6">Key Design Decisions</a>
        </aside>

        <div>
          <div class="design-section" id="design-1">
            <h2>System Design</h2>
            <h3>System architecture diagram<img src="Gripper-wirring-diagram.pdf" width="800px" height="2100px"/>
            <p>The Gripper splits control across 3 boards. A Raspberry Pi 5 is the brain, taking input from the Xbox controller and the Viam dashboard, then sending commands over USB serial to 2 ESP32s. One ESP32 runs the arm and the other one runs the drink dispensers.</p>
            <p>The arm ESP32 controls 5 stepper motors through motor drivers and a servo for the claw. 2 steppers power the linear actuators for the shoulder and elbow, one turns the base, and 2 drive the wrist through the differential drive. The dispenser ESP32 controls a relay module that opens and closes drink valves.</p>
            <p>All 5 stepper motors use the 24 V DC supply.</p>
            <div class="card figure"><img src="images/system-architecture.png" alt="System architecture diagram showing power, controllers, drivers, motors and outputs"></div>
            <h3>Wiring diagram<embed src="Gripper-wirring-diagram.pdf">
            <p>The wiring has 3 main parts: the Raspberry Pi, the arm, and the drink dispenser. The Pi connects to both ESP32s and the Xbox controller over USB. The arm motors are controlled by the ESP32 through 2 signals, step and direction, with each driver powering its motor through 4 wires. The claw gets its signal from the arm ESP32 and has its own 6 V supply. Potentiometers on the shoulder and elbow joints tell the ESP32 where the joints are. One DC supply powers all 5 motor drivers. The e-stop cuts power from that supply, so it can stop the motors even if the software fails. The claw servo is on a separate supply, so the e-stop does not cut it. The dispenser ESP32 switches 3 relays, one for each drink. The valves run on 110 V AC through a fuse, and the relays keep that away from the low-voltage electronics.</p>
            <!-- Replace the ph-img div with an <img> when the wiring diagram is ready -->
            <div class="card figure"><div class="ph-img diagram"></div></div>
            <h3>Mechanical diagram</h3>
            <p>Our mechanical design uses 5 stepper motors and 1 servo to drive the arm and claw. The right column shows how the arm stacks. Each section holds everything after it, meaning the weight near the claw is the most costly. The base works with a motor turning a small pinion inside a very large ring gear. The big gear reduction makes the turns slow and precise. For the shoulder and elbow, each motor turns a lead screw, which pushes and pulls a section of the arm. These joints carry a lot of the weight, so their design is very important, and the lead screws will hold their position even with the power off. In the wrist, both motors sit close to the elbow to keep weight away from the end of the arm. Each motor runs through a gearbox and a belt to the bevel gear differential. Turning the motors the same way pitches the wrist, and turning them opposite ways rotates it. The claw works with one servo turning a pinion between 2 racks, so the jaws close simultaneously and the cup stays centered between them.</p>
            <div class="card figure"><img src="images/mechanical-architecture.png" alt="Mechanical architecture diagram showing how each motor drives its joint and how the arm sections stack"></div>
            <h3>Software diagram</h3>
            <p>The Gripper’s software has three layers: user input, the Raspberry Pi, and the ESP32s. The Xbox controller and the Viam dashboard both connect through Viam, where the teleop control turns button presses and stick movements on the Xbox controller into commands for the arm and dispensers. The Raspberry Pi passes those commands to the ESP32s as short lines of text.</p>
            <p>Each ESP32 runs its own distinct main.cpp. The arm code handles motor timing, acceleration, position limits, and the math that controls both wrist motors. The arm’s potentiometers report their positions back to the Pi 20 times a second, giving the dashboard the live position readings.</p>
            <p>We designed the software to be able to stop when something goes wrong. The motors start disabled and joints stop moving if their commands cut out for a quarter of a second. If the dispenser hears nothing for a second, it closes every valve.</p>
            <div class="card figure"><img src="images/software-diagram.png" alt="Software diagram linking the ESP32s, Raspberry Pi 5, Viam cloud, Xbox controller and dashboard"></div>
            <h3>Source code and dependencies</h3>
            <p><a href="https://github.com/ChritiKalHex/the-gripper" target="_blank" rel="noopener" style="text-decoration:underline;">Full source code on GitHub</a></p>
            <div class="card" style="padding:0; overflow-x:auto;">
              <table class="deps">
                <thead><tr><th>Dependency</th><th>Runs on</th><th>Used for</th></tr></thead>
                <tbody>
                  <tr><td>viam-sdk 0.85.2</td><td>Raspberry Pi</td><td>Viam connection</td></tr>
                  <tr><td>pyserial</td><td>Raspberry Pi, laptop tools</td><td>USB serial</td></tr>
                  <tr><td>typing-extensions</td><td>Raspberry Pi</td><td>Python typing</td></tr>
                  <tr><td>opencv-python-headless, numpy</td><td>Raspberry Pi</td><td>Camera code (not used in the final version)</td></tr>
                  <tr><td>PlatformIO, Arduino framework</td><td>ESP32s</td><td>Building and uploading firmware</td></tr>
                  <tr><td>ESP32Servo</td><td>Arm ESP32</td><td>Claw servo</td></tr>
                  <tr><td>ESP32Encoder</td><td>Arm ESP32</td><td>Base encoder</td></tr>
                  <tr><td>@viamrobotics/sdk</td><td>Dashboard</td><td>Viam connection</td></tr>
                  <tr><td>typescript-cookie</td><td>Dashboard</td><td>Reading the Viam login</td></tr>
                  <tr><td>TypeScript, Vite</td><td>Dashboard</td><td>Building the web app</td></tr>
                  <tr><td>pygame</td><td>Laptop tools</td><td>Reading the Xbox controller</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="design-section" id="design-2">
            <span class="tag">Mechanical design</span>
            <h2>Forearm</h2>
            <p>The forearm contains the wrist and drives it with a differential drive. 2 NEMA 23 stepper motors sit in the bottom of the forearm, near the elbow, running through a 2-stage HPR42 planetary gearbox for torque. Each gearbox then turns a pulley, and timing belts carry that motion up the length of the forearm to a bevel gear differential at the wrist. When both motors turn the same direction, the wrist pitches up and down. When the motors turn in opposite directions, the wrist rotates. Putting the motors at the bottom instead of at the wrist keeps weight away from the end of the arm, reducing load on the elbow and shoulder linear actuators. The design also includes belt tensioners on each belt so the belts don’t skip teeth. The structure of the forearm is 2 side plates held apart by support bars. The plates have lightening cutouts.</p>
            <div class="card cad three">
              <img src="images/forearm-1.png" alt="CAD model of the forearm with both side plates">
              <img src="images/forearm-2.png" alt="CAD model of the forearm with a side plate hidden to show the belts and pulleys">
              <img src="images/forearm-3.png" alt="Front view of the forearm showing motors, gearboxes and the bevel gear differential">
            </div>
          </div>
          <div class="design-section" id="design-3">
            <span class="tag">Mechanical design</span>
            <h2>Shoulder</h2>
            <p>The shoulder and elbow are driven by linear actuators instead of the conventional rotary motors. Each actuator is a stepper motor that turns a lead screw. For the shoulder, one end of the linear actuator is attached to the base, while the other end is attached to the shoulder through a threaded coupler. For the elbow, one end is attached to the shoulder, while the other end is attached to the forearm through a threaded coupler. A linear actuator gives a large mechanical advantage and holds its position when unpowered because a lead screw can’t be back driven. The triangular base plates hold the shoulder pivot and the bottom mount for the shoulder’s actuator. Every pivot runs on an 8 mm shaft supported by a flange bearing and a thrust bearing, and shaft collars hold the joint together side to side. This lets the joints rotate smoothly while the thrust bearing takes the sideways load from the arm’s weight.</p>
            <div class="card cad ">
              <img src="images/shoulder-1.png" alt="CAD model of the base plates, shoulder and linear actuators">
              <img src="images/shoulder-2.png" alt="Shoulder with a side plate hidden to show the actuator connection">
            </div>
          </div>
          <div class="design-section" id="design-4">
            <span class="tag">Mechanical design</span>
            <h2>Rotating base</h2>
            <p>The rotating base turns the entire arm around its vertical axis. The base itself is about 17 inches across and has 2 main plates. It has one fixed bottom plate and a rotating top plate that the arm mounts to. A large internal gear sits between the 2 plates. A stepper motor mounted to the top plate drives a small pinion gear inside the ring. As the pinion turns, it moves around the large gear and brings the whole arm with it. The assembly generates enough torque to move the weight of the arm through a very large stepper (NEMA 34) and a ~1:4 gear ratio. The wide base spreads the arm’s weight and keeps it from tipping when it reaches out.</p>
            <div class="card cad ">
              <img src="images/rotating-base-1.png" alt="CAD model of the rotating base">
              <img src="images/rotating-base-2.png" alt="Rotating base with the top plate hidden to show the internal gear and pinion">
            </div>
          </div>
          <div class="design-section" id="design-5">
            <span class="tag">Mechanical design</span>
            <h2>Claw</h2>
            <p>The claw is a parallel gripper driven by a single servo. The servo turns a central pinion gear between 2 racks, with one rack being attached to each jaw. When the pinion turns, the racks slide in opposite directions so both jaws open and close together and stay centered on the object. The jaws have curved fingers shaped to wrap a cup, which helps to hold the cup securely without squeezing it very hard. The back of the claw has a round mounting plate that is attached to the wrist differential output. The whole claw is 3D printed to keep it cheap and light, as every bit of weight at the end of the arm adds lots of load to the joints behind it.</p>
            <div class="card cad ">
              <img src="images/claw-1.png" alt="CAD model of the claw and its round mounting plate">
              <img src="images/claw-2.png" alt="Claw showing the pinion between two racks and the curved jaws">
            </div>
          </div>
          <div class="design-section" id="design-6">
            <span class="tag">Why we built it this way</span>
            <h2>Key Design Decisions</h2>
            <div class="proto-grid">
              <div class="card">
                <h3>Linear Actuators vs. DC Motors</h3>
                <p>The shoulder and elbow carry the most load, since they lift the rest of the arm plus a full cup. 
                  A DC motor at the joint would need a large gearbox and constant feedback to hold that weight, and would be very expensive to acquire.
                  We chose stepper-driven linear actuators, which push on the arm away from the joint for more leverage 
                  and let us command position in millimeters. The tradeoff is speed, which matters less when carrying an open drink.</p>
              </div>
              <div class="card">
                <h3>Differential Drive</h3>
                <p>Two stepper motors move the wrist through a set of bevel gears. When the side gears turn 
                  the same way, the wrist pitches up and down. When they turn opposite ways, it rotates. Both motors contribute to both motions, 
                  and neither has to ride on the moving part of the wrist.</p>
              </div>
              <div class="card">
                <h3>Wrist</h3>
                <p>As the shoulder and elbow move, the cup tilts with them, so the wrist needs pitch to keep it level and rotation to line it up. 
                  We 3D printed the gears. Our wrist is based on <a href="https://doi.org/10.5281/zenodo.23287814" style="text-decoration:underline;">3DPDiffWrist by tiago</a> (CC BY-SA 4.0).</p>
              </div>
              <div class="card">
                <h3>Claw Shape and Design</h3>
                <p>The claw uses a rack and pinion driven by a single servo, so both sides close together and the cup stays centered. 
                  We shaped the jaws to be curved to better hold a cup without excessive force, after trying flat jaws and finding we needed a lot of force to keep the cup from slipping.</p>
              </div>
              <div class="card">
                <h3>Dashboard</h3>
                <p>We built a web dashboard with Viam so the arm can be run from a browser. 
                  It moves each joint, controls the claw, and shows live joint angles.</p>
                <img src="images/dashboard.png" alt="Viam dashboard with a stop button, drink buttons, and controls for each joint" style="display:block; width:100%; max-width:420px; margin:14px auto 0; border-radius:12px;">
                <p style="font-size:13px; text-align:center; margin:8px 0 0;">The Viam dashboard, shown in demo mode</p>
              </div>
              <div class="card">
                <h3>Controller</h3>
                <p>We started with a motion-sensing glove and moved to an Xbox controller because the glove became too complicated and expensive. 
                  The triggers drive the shoulder and elbow, the right stick turns the base, and the left stick moves the wrist. 
                  Pressing B stops the arm and closes every valve, and the same thing happens if the controller disconnects.</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- ===================== PROCESS ===================== -->
  <section class="page" id="process">
    <div class="container">
      <div class="page-head">
        <div class="idx">03</div>
        <div><h1>Process</h1><div class="sub">How a cotton candy arm became a drink maker</div></div>
      </div>

      <div class="timeline">
        <div class="card tl-item">
          <div class="badge">1</div>
          <span class="tag">October 20-23</span>
          <h3>Ideation</h3>
          <!-- TODO: add the silly early ideas once the team remembers them -->
          <p>We started the project with the initial idea of a large robot arm controlled using your hand. After discussion with the teaching team and evaluation of skills and the amount of time we had, we decided to scale back the size of the arm to about 3 feet maximum height.</p>
          <div class="tl-media one">
            <img src="images/sketch-motors.jpg" alt="Notebook sketch of an arm with a motor at each joint, a turntable and a claw">
          </div>
        </div>
        <div class="card tl-item">
          <div class="badge">2</div>
          <span class="tag">October 27-30</span>
          <h3>Initial idea</h3>
          <p>Our initial MVP goal was to have a robot arm that was capable of making cotton candy. This would be an arm with two linear actuators and a claw that could rotate 360 degrees, working with a premade cotton candy machine. Our stretch goal for after this was an arm with a fully integrated rotating base that is capable of making a cup of tea.</p>
          <div class="tl-media">
            <img class="slide" src="images/first-goals-slide.jpg" alt="Goals slide from our first presentation: cotton candy MVP and tea-making aspirational goal">
            <img class="slide" src="images/first-architecture-slide.jpg" alt="MVP system architecture slide from our first presentation">
            <img src="images/sketch-linear-actuators.jpg" alt="Notebook sketch of the arm with two linear actuators, a wrist motor and a claw">
            <img class="slide" src="images/first-arm-cad.jpg" alt="First Onshape model of the arm">
          </div>
        </div>
        <div class="card tl-item">
          <div class="badge">3</div>
          <span class="tag">November 2-6</span>
          <h3>Created initial prototype</h3>
          <p>We created a fiberboard and wood prototype of the shoulder and elbow, driven by linear actuators and controlled with a simple script that moved the joints by the number of steps inputted. This prototype was created to decide if we were going to continue with the linear actuators.</p>
          <div class="tl-media three">
            <img src="images/prototype.jpg" alt="Fiberboard and wood prototype of the shoulder and elbow">
            <video controls muted playsinline preload="none" poster="images/prototype-elbow.jpg" aria-label="Video of the prototype elbow moving"><source src="images/prototype-elbow.mp4" type="video/mp4"></video>
            <video controls muted playsinline preload="none" poster="images/prototype-shoulder.jpg" aria-label="Video of the prototype shoulder lifting"><source src="images/prototype-shoulder.mp4" type="video/mp4"></video>
          </div>
          <p>This prototype showed us that a lot of the concerns we had about the linear actuator design were true. The arm moved very slowly and would skip steps if driven quickly.</p>
        </div>
        <div class="card tl-item">
          <div class="badge">4</div>
          <span class="tag">November 9-18</span>
          <h3>Initial changes from prototype</h3>
          <p>After our concerns with the linear actuators turned out to be true, we considered a belt-driven elbow for range of motion. After doing research into the cost of this route, we decided to keep the linear actuator design for budget and time. We decided to add a differential drive for the wrist to try to make up for some of the shortcomings of the linear actuator design, and it would add a lot of range of motion and would be able to move fairly fast. We also decided to use an Xbox controller for our teleop control, as it was a simple and familiar way to control it.</p>
        </div>
        <div class="card tl-item">
          <div class="badge">5</div>
          <span class="tag">November 19 - December 2</span>
          <h3>Goal pivot</h3>
          <p>After the changes in design, we realized that our design at this point was much more tailored to our final design than our MVP, so much so that it would barely be able to complete our MVP task. After discussing this, we decided to simplify our timeline into one goal: making drinks. We decided on this task as our linear actuator design was much more suited to holding something heavy and moving it slowly, exactly what is necessary for moving a cup full of liquid. We decided to create a separate device that dispenses different liquids using solenoids. This made the task we were designing around much more concrete and simple, and gave more justification for using linear actuators.</p>
        </div>
        <div class="card tl-item">
          <div class="badge">6</div>
          <span class="tag">December 2-7</span>
          <h3>Software Design Pivot</h3>
          <p>Shortly after our pivot, we also added to our control system. We decided we had too many moving parts to only use an Xbox controller to control the arm, so we created a dashboard that can control not only the movements of the arm, but also how fast it moves and the dispensing of the liquids.</p>
        </div>
        <div class="card tl-item">
          <div class="badge">7</div>
          <span class="tag">November 30 - December 15</span>
          <h3>Fabrication</h3>
          <p>We started fabrication planning to make the whole structure out of metal, but we couldn’t use the water jet because of the cost, so we pivoted to wood. We cut all of the big parts out of plywood on the laser cutter and braced it with meiter joints and homemade L-brackets. We made the linear actuator brackets out of aluminum using the plasma cutter, and lathed shafts for the joints. We built the base first, then the shoulder, and then assembled the claw. After that, we mounted the control box and power supply. The forearm took a while to assemble, so we did not have enough time to finish the drink dispenser. We were in a pretty difficult time crunch by the end, leading to a fabrication rush which caused some issues in the final design.</p>
          <div class="tl-media three">
            <img src="images/base-assembly.jpg" alt="Rotating base and shoulder during assembly">
            <img src="images/forearm-assembly.jpg" alt="Assembling the forearm">
            <img src="images/team-assembly.jpg" alt="Team members wiring and assembling the arm">
          </div>
        </div>
        <div class="card tl-item">
          <div class="badge">8</div>
          <span class="tag">December 17</span>
          <h3>Final design</h3>
          <p>The final design ended up only semi-functional. The base, shoulder, and elbow worked great, but the forearm and claw had wiring and tension issues that kept them from working properly. The wrist could pitch in both directions, but only one of its two motors was properly wired. The arm was controlled with both the Xbox controller and the dashboard, and had an emergency stop button. Unfortunately, the arm was not able to complete its task, but with a little more time we think we could have fixed the wiring and gotten it fully working.</p>
          <div class="tl-media three">
            <img src="images/final-arm.jpg" alt="The assembled arm">
            <video controls muted playsinline preload="none" poster="images/wrist-motion.jpg" aria-label="Video of the assembled arm moving its wrist"><source src="images/wrist-motion.mp4" type="video/mp4"></video>
            <img src="images/claw-mounted.jpg" alt="Claw mounted on the wrist">
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- ===================== BUDGET ===================== -->
  <section class="page" id="budget">
    <div class="container">
      <div class="page-head">
        <div class="idx">04</div>
        <div><h1>Budget</h1><div class="sub">What it cost and where the parts came from</div></div>
      </div>

      <div class="budget-layout">
        <div class="card" style="padding:0; overflow-x:auto; min-width:0;">
          <table>
            <thead><tr><th>Item</th><th>Qty</th><th>Cost</th><th>Source</th></tr></thead>
            <tbody>
              <tr><td><a href="https://a.co/d/0dReuvga" target="_blank" rel="noopener">TB6600 stepper motor drivers</a></td><td>2</td><td>$16.67</td><td>Class-funded</td></tr>
              <tr><td><a href="https://a.co/d/0fa7U2Vw" target="_blank" rel="noopener">PLA filament</a></td><td>2 kg</td><td>$28.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.omc-stepperonline.com/nema-23-stepper-motor-2-4nm-339-79oz-in-4a-57x57x82mm-8mm-shaft-4-wires-23hs32-4004s" target="_blank" rel="noopener">StepperOnline 23HS32-4004S NEMA 23 stepper motor (shoulder)</a></td><td>1</td><td>$26.00</td><td>Borrowed</td></tr>
              <tr><td><a href="https://a.co/d/0dvaOV9X" target="_blank" rel="noopener">ESP32-S3 development board set</a></td><td>1 set</td><td>$20.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.speedymetals.com/p-2406-18-6061-t651-aluminum-plate.aspx" target="_blank" rel="noopener">Aluminum, about 1 sq ft (priced as 12 × 12 × 1/8 in 6061)</a></td><td>1</td><td>$29.22 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://andymark.com/products/1-2-in-steel-hex-shaft-stock" target="_blank" rel="noopener">Hex shaft</a></td><td></td><td>$5.00</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0D9L8DL1L" target="_blank" rel="noopener">Electrical slip ring, 12.5 mm, 300 RPM, 6 wires, 2 A</a></td><td>1</td><td>$10.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0F4XQ3YKV" target="_blank" rel="noopener">MF148ZZ flanged ball bearings</a></td><td>20</td><td>$10.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0DP9DZVG1" target="_blank" rel="noopener">Snap rings kit</a></td><td>330 pcs</td><td>$6.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B095W2S1J5" target="_blank" rel="noopener">TAILONZ 1/4" NPT 110 VAC solenoid valve, 2-position 3-way (3V210-08)</a></td><td>1</td><td>$13.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0GPX3VB7J" target="_blank" rel="noopener">M4 hex standoffs, screws &amp; nuts</a></td><td>1 kit</td><td>$33.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.omc-stepperonline.com/mgl-series-planetary-gearbox-gear-ratio-20-1-backlash-45arc-min-for-5mm-shaft-standard-nema-17-stepper-motor-mgl17-g20" target="_blank" rel="noopener">StepperOnline MGL17-G20 planetary gearboxes, 20:1, 42 mm (forearm)</a></td><td>2</td><td>$63.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://a.co/d/0bipzd9w" target="_blank" rel="noopener">8 mm bore shaft collars, nickel-plated steel (12-pack)</a></td><td>2 packs</td><td>$18.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://a.co/d/04npkATL" target="_blank" rel="noopener">F688ZZ flanged ball bearing</a></td><td></td><td>$9.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://a.co/d/0bvkRZWz" target="_blank" rel="noopener">Uxcell F8-14M thrust ball bearings</a></td><td>4</td><td>$6.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://a.co/d/045Af9Hg" target="_blank" rel="noopener">NOYITO rotation angle sensor, 10K pot, analog output (SV01A103AEA01R00)</a></td><td>2</td><td>$4.00</td><td>Class-funded</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B07YQKF45Q" target="_blank" rel="noopener">Main power slip ring</a></td><td>1</td><td>$24.49</td><td>Class-funded</td></tr>
              <tr><td><a href="https://a.co/d/0dReuvga" target="_blank" rel="noopener">TB6600 stepper motor drivers, second order</a></td><td>3</td><td>$25.00</td><td>Class-funded</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B07R2F97T9" target="_blank" rel="noopener">Drink maker tubing</a></td><td></td><td>$14.00</td><td>Borrowed</td></tr>
              <tr><td><a href="https://a.co/d/0a70y9Yq" target="_blank" rel="noopener">Uxcell 6706-2RS deep groove ball bearings, 30 × 37 × 4 mm, double sealed</a></td><td>2</td><td>$9.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0DTSXJH67" target="_blank" rel="noopener">PATIKIL 37 mm ID internal retaining rings / E-clips</a></td><td>10</td><td>$6.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0F6X7HGWY" target="_blank" rel="noopener">Uxcell F8-14M thrust ball bearings, 8 × 14 × 4 mm, second order</a></td><td>8</td><td>$9.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0DZ6JPG4C" target="_blank" rel="noopener">IP67 waterproof junction box with mounting plate, 280 × 190 × 130 mm</a></td><td>1</td><td>$16.00</td><td>Class-funded</td></tr>
              <tr><td><a href="https://a.co/d/04sQ5AS8" target="_blank" rel="noopener">TUOFENG 22 AWG solid wire kit, 6 colors × 30 ft</a></td><td>1 kit</td><td>$16.00</td><td>Class-funded</td></tr>
              <tr><td><a href="https://a.co/d/0e9K1ddq" target="_blank" rel="noopener">Taidacent slip ring, 3 wires, 15 A, 22 mm diameter</a></td><td>1</td><td>$30.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0CK2FCG1K" target="_blank" rel="noopener">Raspberry Pi 5 (8 GB)</a></td><td>1</td><td>$60.00</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.zyltech.com/store/lead-screws-rods-and-rails/lead-screws-acme-1-2-10/" target="_blank" rel="noopener">Lead screws with nuts, 1/2-10 ACME (linear actuators)</a></td><td>2</td><td>$29.90 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.omc-stepperonline.com/3pcs-e-series-nema-23-stepper-motor-bipolar-1-8deg-1-26-nm-178-04oz-in-2-8a-57x57x56mm-4-wires-3-23he22-2804s" target="_blank" rel="noopener">StepperOnline E Series 2.8 A NEMA 23 stepper motors, 3-pack (elbow and wrist)</a></td><td>3</td><td>$31.00</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.dougdeals.com/superior-m092-fd-302-slo-syn-synchronous-stepping-motor-dc-steps-200-rev-1-65v/" target="_blank" rel="noopener">Superior Electric SLO-SYN M092-FD448E stepper motor (rotating base)</a></td><td>1</td><td>$49.29 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="http://www.aliexpress.com/item/Gws-servo-double-bearing-large-servo-mg-s689-2bb-30kg-large-torque-160g/1412686861.html" target="_blank" rel="noopener">GWS S689-2BB/MG/JR giant servo (claw)</a></td><td>1</td><td>$55.79 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B095W2S1J5" target="_blank" rel="noopener">Additional 3V210-08 solenoid valves</a></td><td>2</td><td>$26.00 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://us.elegoo.com/products/elegoo-8-channel-relay-module-kit" target="_blank" rel="noopener">8-channel relay module for dispenser valves</a></td><td>1</td><td>$9.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B0DPKHYY1T" target="_blank" rel="noopener">HPMN DC power supply, 24 V, 20 A, 480 W</a></td><td>1</td><td>$24.99</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://contactordepot.com/products/sc-mushroom-pushbutton-stayput-1red-w-single-station-box" target="_blank" rel="noopener">Emergency stop button</a></td><td>1</td><td>$14.45 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.ebay.com/itm/187891693975" target="_blank" rel="noopener">Timing belts, forearm</a></td><td>2</td><td>$17.12 est.</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.amazon.com/dp/B076C25CDW" target="_blank" rel="noopener">Push-fit fittings for dispenser, 1/4"</a></td><td>1 pack</td><td>$13.29 est.</td><td>Team-supplied</td></tr>
              <tr><td><a href="https://www.woodcraft.com/products/woodcraft-woodshop-baltic-birch-plywood" target="_blank" rel="noopener">Plywood and lumber</a></td><td></td><td>$14.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.homedepot.com/b/Building-Materials-Glass-Plastic-Sheets-Acrylic-Sheets/12-24/Clear/N-5yc1vZc9x2Z1z1b0kbZ1z1dii4" target="_blank" rel="noopener">Acrylic sheet for dispenser, 12 × 12 × 1/4 in</a></td><td>1</td><td>$15.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.microsoft.com/en-us/d/xbox-wireless-controller/8xn59crbsqgz" target="_blank" rel="noopener">Xbox controller</a></td><td>1</td><td>$64.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.waveshare.com/psu-27w-usb-c-b.htm?sku=27775" target="_blank" rel="noopener">Raspberry Pi power supply, USB-C, 5 V 5 A (PSU-27W-USB-C-US-B)</a></td><td>1</td><td>$6.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.hiwonder.com/products/power-adapter-6v-5a" target="_blank" rel="noopener">Claw servo power supply, 6 V 5 A</a></td><td>1</td><td>$7.99 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://www.jameco.com/z/IEC-GS-1-100-Adam-Technologies-Power-Entry-Module-C14-Unfiltered-Male-3-Position-250VAC-15A-Switch-Fused-for-1mm-Panel-Thickness_2095525.html" target="_blank" rel="noopener">AC inlet with fuse holder for dispenser (IEC-GS-1-100)</a></td><td>1</td><td>$5.19 est.</td><td>Borrowed</td></tr>
              <tr><td><a href="https://a.co/d/0dReuvga" target="_blank" rel="noopener">TB6600 stepper motor driver (spare, not on the final robot)</a></td><td>1</td><td>$8.33</td><td>Class-funded</td></tr>
            </tbody>
          </table>
        </div>
        <div class="card total-card">
          <p>Class funds spent</p>
          <div class="big">$110.49</div>
          <p>Team members supplied another $343.4 in parts at their own expense, and $390.1 in parts was borrowed.</p>
          <p>Value of the parts on the final robot: $844..09.</p>
          <p>Costs marked "est." are listing prices for the same or a similar part.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- ===================== LEARNINGS ===================== -->
  <section class="page" id="learnings">
    <div class="container">
      <div class="page-head">
        <div class="idx">05</div>
        <div><h1>Learnings</h1><div class="sub">What building The Gripper taught us</div></div>
      </div>

      <p>Our final design looks much different from the one we started with. Most of what we learned came from moments where things didn’t work and we had to make a change.</p>

      <div class="learn-grid">
        <div class="card learn"><span class="n">01</span><h3>Prototype the hardest part first</h3><p>We had concerns about the linear actuator design from the start, so we started by prototyping that part. We built a very simple fiberboard version of the shoulder and elbow to test this design. It confirmed our concerns about speed and skipped steps. Finding this out early let us plan for these shortcomings of the finished product.</p></div>
        <div class="card learn"><span class="n">02</span><h3>Pick a goal that fits the design</h3><p>We started out making cotton candy, but the more we designed, the more we moved away from this task. Switching to making drinks instead turned the design’s biggest flaw into a good fit, as a cup full of liquid needs to be moved slowly anyway. Having one goal also helped us to make design decisions more effectively.</p></div>
        <div class="card learn"><span class="n">03</span><h3>Scope is important</h3><p>We started with the idea for a 5-foot hand-controlled arm, and ended up at a 3-foot arm controlled by an Xbox controller. Cutting stuff was hard but let us focus on other things that were more important. Budget and time were the two biggest factors in our design.</p></div>
        <div class="card learn"><span class="n">04</span><h3>Plan for things to break</h3><p>A 3-foot moving arm can be very dangerous if something fails, so we built the software to stop everything if commands cut out. We learned to think about what would happen if something failed because we were working on something so large.</p></div>
      </div>
    </div>
  </section>

  <!-- ===================== DOCS ===================== -->
  <section class="page" id="docs">
    <div class="container">
      <div class="page-head">
        <div class="idx">06</div>
        <div><h1>Docs</h1><div class="sub">Our code and CAD</div></div>
      </div>

      <div class="doc-list">
        <a href="https://github.com/ChritiKalHex/the-gripper" target="_blank" rel="noopener" class="card doc-row"><div><h3>GitHub Repository</h3><p style="margin:0;">All of our code, hardware files, and website source.</p></div><span class="arrow">→</span></a>
        <a href="https://olin.onshape.com/documents/4eff1a132702e342dfd0c565/w/07a43ec5533250cabb8ab519/e/7486cc05c9f88d3951658137?aa=true&amp;renderMode=0&amp;uiState=6b248dcc330ba7a12d9096b3" target="_blank" rel="noopener" class="card doc-row"><div><h3>CAD Model</h3><p style="margin:0;">The full 3D model of the arm, wrist, and claw in Onshape.</p></div><span class="arrow">→</span></a>
      </div>

      <h2>Photos</h2>
      <div class="photo-grid">
        <img class="photo" src="images/sketch-wrist.jpg" alt="Sketch of the wrist assembly and arm">
        <img class="photo" src="images/sketch-claw-mount.jpg" alt="Sketch of the claw mounting plates">
        <img class="photo" src="images/early-claw-cad.jpg" alt="Early CAD model of the claw">
        <img class="photo" src="images/prototype.jpg" alt="Prototype arm on the workbench">
        <img class="photo" src="images/actuator-test.jpg" alt="Testing a linear actuator by moving a PVC pipe up and down">
        <img class="photo" src="images/sensor-wiring.jpg" alt="Wiring small components by hand">
        <img class="photo" src="images/dispenser-board.jpg" alt="Dispenser board with relays and solenoid valves">
        <img class="photo" src="images/control-box.jpg" alt="Control box with the emergency stop button">
      </div>
    </div>
  </section>

</main>

<footer>
  <div class="foot">
    <div>
      <h4>The Gripper</h4>
      <p style="color:inherit;">A drink-making robot arm</p>
    </div>
    <div>
      <div class="label">Pages</div>
      <a href="#design">Design</a><a href="#process">Process</a><a href="#budget">Budget</a>
    </div>
    <div>
      <div class="label">About</div>
      <span>Olin College of Engineering<br>Principles of Integrated Engineering • 2026</span>
    </div>
  </div>
  <div class="copy">© 2026 The Gripper</div>
</footer>

<script>
  // Simple hash router: shows one page at a time (#home, #team, ...)
  const pages = [...document.querySelectorAll('.page')].map(p => p.id);

  function route() {
    const hash = location.hash.slice(1) || 'home';
    // Links inside a page (e.g. #design-2) open their parent page and scroll to that section
    const target = document.getElementById(hash);
    const page = pages.includes(hash) ? hash : (target && target.closest('.page') ? target.closest('.page').id : 'home');

    document.querySelectorAll('.page').forEach(p => p.classList.toggle('active', p.id === page));
    document.querySelectorAll('.nav ul a').forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + page));

    if (pages.includes(hash)) window.scrollTo(0, 0);
    else if (target) setTimeout(() => target.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  }

  window.addEventListener('hashchange', route);
  route();
</script>
</body>
</html>
