---
title: "Why I built Divemap, a platform for scuba divers"
slug: why-i-built-divemap
date: 2026-12-26
description: Why a systems engineer builds an open source, map-first platform for scuba divers, and how it works inside: FastAPI, spatial MySQL, React and AI coding agents.
image: porto-ennea-dive-route.webp
imageAlt: A dive route near Athens, Greece
---
For the past 1,5 years most of my free time has gone into one side project: [Divemap](https://divemap.blue), an open source platform for scuba divers. People who know me keep asking a fair question. Why does a systems engineer spend his nights and weekends building a diving web app? The short answer: most divers keep diving the same few dive sites for years, and I wanted to change that. The long answer has two parts, why it exists and how it is built, so this post covers both. To be honest, curiosity is also one of the main motivations. I learn new technology best on a real project rather than a tutorial, and Divemap made me learn FastAPI, spatial SQL and more React and CSS than I ever wanted to.

## The problem

My logbook history is, I think, the common one. My dives lived in [Subsurface](https://subsurface-divelog.org/) (desktop and mobile) and [Shearwater](https://play.google.com/store/apps/details?id=com.shearwater.dive&hl=en_US) app (mobile only)…Yes 2 dive log applications. Between dives I researched new dive sites the way everyone does: talking with friends about where they’ve recently been, reading very old forum threads, a couple of Facebook groups, scuba diving center websites of very different quality, and Instagram posts.

Subsurface does many things well. It is proper open source, it stores your dives in a sane XML format, and its deco calculations are solid. It is also an old-style desktop application, built around a single diver and their logbook. But you can’t ask it which sheltered sites near Athens you can dive when the wind picks up from the south, it’s not a tool for this job. There is no real map, no community layer, no notion of dive sites as first class citizens with entry points, hazards and depths.

The Shearwater app does what it promises: it pulls the logs off the computer and shows them to you. Then it keeps them. Getting your data out is possible, but you are not the intended use case. Most proprietary logging apps treat your dive history the same way: you can look at your data only through their app. Sharing data is not their core business.

Dive site information is worse, because it is scattered and there is no single place that has it. The typical answer to “where to dive around Naxos island” is a forum thread from 2011, you’re lucky if a Facebook post has coordinates pasted as plain text, and a center website that renders fine until you open it on a phone. Nothing is structured, nothing links to anything, and the person who wrote the most useful trip report moved on years ago.

There are many new dive apps coming out all the time, and most of them take the same approach: they scrape existing websites that contain dive site information, mainly SSI and PADI, and they copy/paste that information into a new UX. This may be useful for some use cases, but the result is another aggregator of unverified (or semi-verified) data. A new interface on top of the same data does not solve the real problem.

## Scuba diving the same sites over and over

There is another problem that is less obvious, and it took me a while to notice it. Most scuba divers get certified at one diving center and stay there. That scuba diving center dives the sites within easy reach of its base, usually 10 to 15 of them, and its regulars dive the same sites over and over. Eventually most of these people get bored and stop diving. The area around these diving centers may hold dozens more dive sites, but trying a new one means knowing how to get safely to the shore, owning a boat or happening to hear about a trip from friends.

This is the main problem Divemap tries to solve. I want scuba divers to see what other sites exist around them, which centers go there, and which dive sites they can go together with their friends without a diving center, so that trying something new is an easy and affordable choice.

All of this led me to a few conclusions. Your dive log is your data. The map should be the product, not an afterthought somewhere behind a form. And diving gets better when divers can see each other’s dives and locations, because the fastest way to find a new spot is a log entry from someone who was just there. When I could not find anything that combined them in a way that I liked, I did what engineers usually do, I started building my own. The first commit in July 2025 called it a “Scuba Dive Site & Center Review Platform”.

## What Divemap is

Divemap is a web-first, map-first platform for scuba divers, released under Apache 2.0 with the code at [github.com/kargig/divemap](https://github.com/kargig/divemap). In plain terms, today it does:

- Dive sites and diving centers on one Leaflet map with clustering, entry types, maximum depths, hazards, marine life and community ratings
- Dive routes drawn on the map with compass bearings and distances, exportable as GPX or KML
- Dive logging with profile charts, gas planning calculators, and a native Bühlmann ZH-L16 implementation with a tissue compartment heatmap
- Imports from Garmin .fit files, Subsurface XML, Suunto exports and SSI CSV files
- Marine weather from Open-Meteo with wind exposure analysis, so you can see which sites stay protected when the weather gets bad
- Upcoming dive trips per center, pulled automatically out of the email newsletters centers use to communicate, so you can see who is going where and when
- An AI assistant you can ask things like “sheltered shore dives near Athens under 18 meters”
- A PWA you can install on your phone with offline caching, an [Android app](https://play.google.com/store/apps/details?id=gr.divemap.twa&hl=en_US), and an iOS sibling in progress
- Buddy lists, encrypted messaging and leaderboards, because diving is a social activity
- A documented API behind all of it, so the backend and its data can be reused by other applications

One thing the list above does not say is where the data comes from. I did not want to build another aggregator of scraped data. Divemap crowdsources dive site and diving center information: every data point has been manually added or edited by a registered diver. This is a deliberate choice. It improves the accuracy of the data, it prevents duplicates, and it builds a community. Scraping data from other sites is very easy, building a community that shares data is harder, but it is more rewarding.

Dive routes need some explanation, because they show the idea of Divemap better than a feature list can. When you drop into a dive site you have practically infinite choices of where to scuba dive, and two divers at the same spot can have completely different dives without ever knowing it. A route with a few points of interest turns the dive into something you can repeat and share with the next person. That is why routes in Divemap are attached to dive sites and built to be shared rather than kept as private notes.

![a dive route near Athens, Greece](porto-ennea-dive-route.webp)

It is deliberately not a Subsurface replacement. Subsurface is a logbook – Divemap is the world around multiple logbooks. If you want a desktop tool to plan deco and print logbooks, Subsurface does that job extremely well. If you want to discover sites, see what conditions and centers surround them, and keep your dives somewhere the web can reach, that is the gap Divemap tries to cover.

The whole platform is also self-hostable. The quick start in the README is three commands: clone, copy the example environment file, docker-compose up. That was a requirement from the beginning. A platform that talks about data ownership should still work if its author loses interest, and the best way to protect a project from becoming abandonware is to make sure other people can run it.

## Architecture

It’s not uncommon for hobby projects to be built like a someone’s production, “use microservices!!”..that usually ends abandoned or with burnout. Divemap is boring on purpose: one repository, one Compose file, three containers in production, four containers in dev. Nginx is in front of everything, proxying the backend API and, in development, the Vite dev server – in production it serves the built frontend bundle directly and forwards API calls. MySQL is the database. The same compose structure runs on my laptop and in production, which avoids most “works on my machine” problems before it starts.

```
# docker-compose.yml, trimmed to the skeleton
services:
  nginx:
    build: ./nginx
    ports: ["80:80"]
    depends_on: [frontend, backend]
  backend:
    build: ./backend
    depends_on: [db]
  frontend:
    build: ./frontend
    depends_on: [backend]
  db:
    image: mysql:lts
```

No queues, no service mesh, no Kubernetes. Each of those gives you something Divemap does not need yet, and each one needs your time and attention in return. If the day comes, splitting the services is an afternoon of work, not a rewrite.

## Backend: FastAPI

The backend is Python 3.13 with FastAPI. I considered Django and Flask before it and ruled them out for various reasons. Django ships an ORM, an admin panel and a set of opinions I did not need, since Divemap is a JSON API with no server-side pages. Flask is minimal, but you assemble the modern parts yourself, one library at a time. FastAPI gave me all three things I wanted: async endpoints for work that is mostly waiting (talking to OpenAI, the Open-Meteo weather API and S3-compatible storage), Pydantic v2 models as the single source of truth for request and response shapes, and an OpenAPI document at /docs that the frontend could develop against from day one. That document is part of the product. Divemap is API-driven by design: the website is the backend’s first client, not its only one, and anyone can build another client against the same documented API.

Database access is plain synchronous SQLAlchemy on PyMySQL, which FastAPI runs in a threadpool, and that has never been the bottleneck. Dependencies are managed with uv, which made dependency installs and upgrades much faster.

Alembic owns the schema, and the container entrypoint runs migrations before the app boots, so a deployment either comes up fully migrated or not at all. Production serves through Gunicorn with Uvicorn workers, with a slowapi-based rate limiter protecting the public endpoints. Authentication is email and password plus OAuth, Google on the web and Apple on iOS (coming soon!) built on PyJWT.

JSON responses go through orjson (meteorjson lately), set as the default response class for the whole app. [meteorjson](https://github.com/trailofbits/meteorjson) is Trail of Bits’ fork of orjson, [created after orjson turned out to carry unpatched critical vulnerabilities](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/) – Divemap moved to it shortly after the fork was announced, which was also a good reminder that you need to watch your dependencies.

```python
from app.json_response import MeteorJSONResponse

app = FastAPI(
    title="Divemap API",
    description="Scuba diving site and center review platform",
    version="1.0.0",
    lifespan=lifespan,
    default_response_class=MeteorJSONResponse,
)
```

## Database: MySQL and just enough spatial

When you say “geospatial” in public, someone will recommend PostgreSQL with PostGIS. I went with MySQL 8.4 LTS instead. Divemap’s spatial needs are narrow and well defined: points near a point, points inside a bounding box, distance between two points. MySQL 8 covers all three with POINT columns that carry SRID 4326, spatial indexes on them, and ST\_Distance\_Sphere for distances. PostGIS has many more functions, that is true, but the extra complexity is for functions this project does not use.

```sql
-- Diving centers within 100km of a point, served by the spatial index
SELECT id, name,
       ST_Distance_Sphere(location, ST_SRID(POINT(:lng, :lat), 4326)) AS distance_m
FROM diving_centers
WHERE ST_Distance_Sphere(location, ST_SRID(POINT(:lng, :lat), 4326)) <= 100000
ORDER BY distance_m
LIMIT 50;
```

## Frontend: React and one bad choice

The frontend is React 18, and it started in July 2025 as a Create React App (CRA) project. I am not a frontend person, which explains many of the poor choices below, and I had no idea CRA had been deprecated months before I used it. I found out later, when I wanted to update node dependencies that had critical problems and learned that the toolchain pinning them, CRA itself, was no longer maintained. I had to deal with it in December 2025, when the migration to Vite finally happened. It was less painful than I expected. The move took an afternoon, most of it waiting for npm install. The project now builds on Vite 8 with Node 22 LTS.

Styling is a mix of things: Tailwind CSS for layout and one-off styling, and Ant Design, antd on desktop and antd-mobile in the app-like pages, for dense stateful components like tables, forms and mobile action sheets. Trying to control every pixel of a component library is a waste of time, so the split is by component type – the moment a component carries real state, it belongs to the library.

![divemap map of dive sites](divemap-dive-sites-map.png)

The map is Leaflet with leaflet.markercluster, not one of the heavier engines. Thousands of dive site markers cluster fine, the library is small and stable, and the parts of a diving map that need custom work are in the data model behind the pins: entry points, depth ranges, hazards, wind exposure. What a diver needs from a map is a correct answer to “can I get in the water there tomorrow”. Server state runs through React Query, forms through react-hook-form validated with Zod, and the PWA layer is vite-plugin-pwa with Workbox. Caching a map application well enough to work on a dive boat with no signal is a big topic, and it deserves its own post.

## Building it with AI agents

Here is the part that would have sounded impossible in 2004, when I started this blog. Most of the code in Divemap was not typed by me. It was written by AI coding agents that turn specifications into code and eventually pull requests. I write the specs, I review every diff, and nothing reaches main without me reading it. The repository is full of files that look like clutter, spec documents, lint configs, container scripts, and those files are what makes this work.

Using an agent in a consistent way matters more than the agent selection itself. Ruff has to pass on the backend and ESLint on the frontend, in CI, on every pull request. Backend tests run only in a throwaway container. Frontend unit tests run on Vitest, and end-to-end flows on Playwright driving a real Chromium.

The loop itself is simple. A feature starts as a [spec file in the repository](https://github.com/kargig/divemap/tree/main/docs/superpowers/specs): what problem it solves, the API shape, the edge cases, what must not regress. An agent picks it up on its own branch/worktree, but what gets commited is my own choice. I select which changes go into a commit and why. I usually open a pull request even though I mostly work alone on this project, and CI judges it before I do. Spec, plan, code generation, commit, pull request, CI, human: that loop has replaced the loop I used to run with myself and a terminal.

The agents work fast and never get tired, but they are frequently wrong. They invent library APIs with complete confidence, they optimize code nobody asked them to optimize, and if you let them, they will break a test to make the test suite pass. None of that is a huge problem for hobby project, nothing that can’t be fixed, because reviewing a diff is an order of magnitude cheaper than writing one, and the specs force me to decide what “correct” means before any code exists. The bottleneck moved from my coding speed to my judgment, which is the right direction for someone who also has a day job. I never really wanted to learn how to write javascript…

The platform a small product team would have built 3 years ago, today is built by a single person with strong opinions who reviews every diff. Whether that is healthy for the industry is a discussion for another post. For a hobby project it simply makes it possible. The interesting engineering problems did not go away: choosing SRID 4326, keeping a spatial index working, designing an import pipeline for four logbook formats. Those decisions are mine. The agents implement. Architecture, schema and anything touching security stay human, and that division of labor works, for me at least.

## Production

Divemap spent its first year and a half on [Fly.io](https://fly.io), and I am still really happy with them. For many months I paid nothing at all for hosting divemap on Fly.io and I’m very thankful for it. I had an elaborate chained container autostart process and together with Cloudflare caching, when the traffic was relatively low the containers went up and down automatically and users barely noticed. As traffic grew, the cost increased a bit more than I expected. In the last 4 months, for running 3 containers 24×7 I was paying ~50€/month. A couple of weeks ago I moved the primary hosting service to a small self-managed VPS on Hetzner running the same Docker Compose stack, mainly to control costs and to better own the database dumps. The Fly machines stay as a warm standby with a read-only MySQL, and a Cloudflare Worker at the apex fails traffic over to Fly.io if/when the primary starts returning errors. Cloudflare is in front of everything else: DNS, Turnstile on the auth forms, and R2, their S3-compatible storage with no egress fees, holds user photos and videos. Cloudflare hosting costs are still zero, whether having Cloudflare watch all traffic for a hobby project is the right choice is a good discussion to have in the future of course.

The point of this arrangement is that things should be easy to maintain, I don’t want an extra day job.

## What comes next

This is the first post of a series about building Divemap. On the list: how the map stack and spatial schema work in detail, the small nightmare of normalizing dive site data, making the PWA useful on a boat with no signal, the assistant and what it took to stop it inventing dive depths and weather conditions, turning diving center newsletters into structured trips, and the full deployment story including the Fly to Compose migration.

The main goal has not changed since the first commit: show divers that there is more to dive around them, and help them get there.

If you dive, [divemap.blue](https://divemap.blue) is open, and the [Android app](https://play.google.com/store/apps/details?id=gr.divemap.twa&hl=en_US) is on Google Play. If you code, the repository is at [github.com/kargig/divemap](https://github.com/kargig/divemap) under Apache 2.0, and pull requests are welcome, the spec files in it show where the project is going. If you find something broken, tell me. There is a lot broken, I keep a list but you can add your issues at [https://github.com/kargig/divemap/issues](https://github.com/kargig/divemap/issues)
