#!/usr/bin/env python3
"""
ACE-Step (musicVLM) infinite generator with FIXED duration.

Uses the real API: /release_task -> /query_result -> /v1/audio.
Duration is controlled via `audio_duration` (10-600 seconds).

Usage:
    python acestep_infinite_duration.py [--host 127.0.0.1] [--port 8001]
                                        [--outdir ./lofi] [--duration 300]
                                        [--min_free_gb 2.0] [--sleep-between 2]

Requires: requests  (pip install requests)

Environment variables (all optional except LLM_API_KEY):
    LLM_API_KEY=sk-...            # required: local LLM lyric generator key
    LLM_HOST=http://127.0.0.1:8082
    LLM_MODEL=QWEN35-4B
    LM_MODEL_PATH=acestep-5Hz-lm-1.7B
    INFERENCE_STEPS=50
    MODEL=acestep-v15-xl-sft
    LLM_MAX_TOKENS=4000
    LLM_TIMEOUT=300
    VOCAL_LANGUAGE=en
"""
import argparse
import datetime
import os
import random
import re
import shutil
import sys
import time
import requests

# ---- config (env vars) ----
LLM_HOST = os.environ.get("LLM_HOST", "http://127.0.0.1:8082")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "QWEN35-4B")
LM_MODEL_PATH = os.environ.get("LM_MODEL_PATH", "acestep-5Hz-lm-1.7B")
INFERENCE_STEPS = int(os.environ.get("INFERENCE_STEPS", "50"))
MODEL = os.environ.get("MODEL", "acestep-v15-xl-sft")
LLM_MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "4000"))
LLM_TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "300"))
VOCAL_LANGUAGE = os.environ.get("VOCAL_LANGUAGE", "en")

# ---- edit these ----
PROMPT_POOL = [
"dark ambient, deep sub bass, subtle pads, slow, atmospheric",
"noir downtempo, muted rhodes, soft brushed drums, late night",
"cyberpunk ambient, warm analog drone, gentle pulse, low-key",
"minimalist dark synth, soft filter sweeps, calm, steady",
"minimal techno, warm bassline, soft kick, hypnotic, uncluttered",
"deep dub techno, echoing chords, gentle groove, underwater feel",
"idm ambient, soft clicks, warm synth pads, thoughtful, steady",
"downtempo electronic, light percussion, mellow keys, focused",
"space ambient, slow evolving pads, soft shimmer, weightless",
"psybient, warm textures, slow tempo, calm, meditative",
"post-rock ambient, clean reverberated guitar, soft swells, quiet",
"tape loop ambient, gentle warble, warm low-end, soothing",
"lo-fi, chill, mellow piano, vinyl crackle, warm",
"lo-fi, jazzy, rainy mood, soft, slow tempo",
"lo-fi, ambient, dreamy, muted, nostalgic",
"lo-fi, hip-hop, mellow drums, warm, relaxed",
"lo-fi, chillhop, study beats, warm, lo-fi piano",
"lo-fi, downtempo, mellow synth, calm, hazy",
"garagerock,fuzzguitar,femaleshoutvocal,60ssurfbeat,raw",
"Japanesegaragepunk,tremologuitar,tambourine,liveroomreverb",
"retrosurfrock,twangylead,girlgroupbackingvocals,lo-fitape",
"darkcinematicbass,cavernoussub,distortedtextures,slowbuild,eerie",
"experimentalelectronic,modulardrones,metallicpercussion,halftime",
"industrialambient,deeplowend,dissonantpads,tension,minimal",
"indiepop,brightbrassstabs,vocoderharmony,handclaps,anthemicchorus",
"quirkypop,spokesteprhythm,ukulele,pitchedvocalchops,upbeat",
"producedpop,layeredgroupvocals,synthswells,punchykick,hopeful",
"darktrap,breathyfemalevocal,eeriesynthlead,hugedrop,minorkey",
"futurebass,pitchedvocalchops,wobblingbass,emotional,cavernousreverb",
"electronictrap,sparseverse,distorted808,festivaldrop,moody",
"deephouse,breathyfemalevocal,warmpianochords,softkick,dreamy",
"melodichouse,airyvocal,pluckedsynth,sunsetgroove,emotional",
"electronicpop,intimatevocal,filteredpads,gentlebassline,hazy",
"hyperpop,distortedbass,brattyvocal,glitchedits,highenergy",
"harddance,aggressivesynth,screamedhook,fasttempo,ravestabs",
"electropunk,clippeddrums,abrasiveleads,chaotic,loud",
"orchestralbass,cinematicbrass,trapdrums,epicchoir,drop",
"hybridtrap,stringostinato,distorted808,darkfanfare,monumental",
"cinematicelectronic,hiphoppercussion,hornsection,tension,powerful",
"IDM,acidbassline,glitchpercussion,detunedpads,restless",
"braindance,preparedpiano,choppedbreaks,eeriemelody,complex",
"ambienttechno,analogwarmth,tapehiss,sparsebeat,hypnotic",
"cloudrap,hazysynth,deep808,laidbackflow,psychedelic",
"psychedelictrap,slowedvocalsample,muffleddrums,woozy,spacious",
"EastCoasthiphop,dustysoulloop,heavykick,confidentdelivery",
"metalcore,screamedverse,soaringcleanchorus,industrialsynth,heavy",
"alternativemetal,droptunedguitars,electronictexture,dramatic,dark",
"industrialmetal,programmeddrums,distortedbass,hauntingmelody,huge",
"electroswing,1920sjazzsample,fouronthefloor,brass,playful",
"swinghouse,cracklingvinyl,uprightbass,filteredhorns,upbeat",
"vintagejazzremix,shufflingbeat,clarinet,retroclub,joyful",
"Frenchtriphop,smokyfemalevocal,dustybreakbeat,warmrhodes,melancholic",
"downtempoelectronic,filteredstrings,softvinylcrackle,latenight",
"leftfieldpop,whisperedvocal,moodybass,sparsedrums,cinematic",
"melodicbass,brightsupersawchords,pitchedvocal,emotionaldrop,wide",
"futurebass,glidingbass,shimmeringarps,uplifting,festival",
"electronicpop,choppedvocals,sidechainedpads,crispdrums,euphoric",
"turntablism,scratchcuts,breakbeat,analogsynth,fourdecks",
"electrobreaks,funkydrummerloop,vinylscratches,raw,playful",
"instrumentalhiphop,choppedsamples,beatjuggling,bass,kinetic",
"darktechno,ominousdrone,metallicpercussion,distortedlead,midtempo",
"industrialelectro,grindingbass,eerievocalchop,warehouse,relentless",
"techhousehybrid,hypnoticarp,punchykick,sinister,minimal",
"Indianfolkmetal,dholdrums,bansuriflute,rapverse,heavyriff",
"numetalfusion,Punjabivocals,distortedguitars,tabla,anthemic",
"folkmetal,tribalpercussion,screamedchorus,sitar,aggressive",
"garagepoppunk,scrappyguitars,gangvocals,fastdrums,youthful",
"indierock,janglingchords,brattyvocal,liveenergy,lo-fi",
"powerpop,hookychorus,handclaps,brightproduction,catchy",
"acidtechno,squelching303,distorteddrums,raw,relentless",
"electro,grittybass,vocodershout,warehouseenergy,punchy",
"techno,modularbleeps,overdrivenkick,dark,driving",
"hardcoretechno,gabberkick,shoutedGermanvocal,EBMbass,rave",
"industrialrave,distorted909,acidline,punkenergy,fast",
"hardtrance,aggressivevocal,hooverstab,relentless,dark",
"dancehalldub,monstroussubbass,patoisvocal,sparseriddim,brutal",
"industrialdub,distortedkick,soundsystempressure,echo,menacing",
"grimedub,clippedvocal,wobblinglowend,minimal,heavy",
"turntablism,scratchcomposition,funkybreaks,hornsample,upbeat",
"instrumentalhiphop,fourDJcuts,swingbeat,party,crisp",
"electroswinghop,slicedvocals,bassgroove,playful,kinetic",
"ambient,warmpiano,softpad,fieldrecording,gentle",
"minimalelectronic,glassysynth,sparsebeat,nostalgic,calm",
"gamesoundtrack,generativetextures,mellowchords,drifting,intimate",
"deltablues,resonatorguitar,stompbox,gravelvocal,raw",
"onemanband,slideguitar,tambourinefoot,dirtyriff,roadhouse",
"bluesrock,distortedharmonica,shufflingbeat,gritty,live",
"electroswing,manoucheguitar,bigbandhorns,housebeat,vintage",
"gypsyjazz,clarinet,choppedvocalsample,upbeat,danceable",
"swingpop,uprightbass,brasssection,filteredintro,joyful",
"darksynth,distortedanalogbass,arpeggiatedlead,horrorsynth,driving",
"synthwave,retrodrummachine,gatedsnare,neon,cinematic",
"outrun,grittysawlead,tapesaturation,chasescene,intense",
"triphop,orientalstrings,scratchcuts,dustybreaks,cinematic",
"abstracthiphop,erhusample,deepbass,vinylcrackle,moody",
"downtempo,jazzyflute,boombapdrums,smoky,eclectic",
"boombap,choppedsoulsample,dustydrums,warmbass,laidback",
"soulflip,gospelvocalchop,swunghats,vinylnoise,classic",
"instrumentalhiphop,filteredloops,crackling,mellow,headnod",
"melodichouse,warmchords,airyvocalchop,groovybass,sunset",
"indiedance,brightplucks,drivingkick,emotional,festival",
"deephouse,filteredvocal,softpiano,gentlearp,intimate",
"progressivehouse,pluckedarp,longbuild,cleanmix,hypnotic",
"minimaltechno,rollingbass,filteredchords,patient,spacious",
"electrohouse,grittylead,sidechainedpads,bigroom,polished",
"electro,punkyvocal,distortedsynth,drivingbeat,indiedance",
"indiedance,fuzzybass,choppedguitar,neon,energetic",
"electrohouse,analogstabs,shoutedhook,gritty,livedrums",
"globalbass,moombahton,dancehallvocal,tropicaldrums,club",
"trap,bigbuild,brasssample,festivaldrop,catchy",
"bailefunk,choppedvocal,heavykick,sweaty,playful",
"electroswing,Balkanbrass,klezmerclarinet,housebeat,festive",
"gypsyswing,tubabass,choppedhorns,upbeat,streetparty",
"swinghouse,romanianstrings,breakbeat,playful,vintage",
"trap,sparseverse,hugedrop,vocalchop,festival",
"EDM,bigroomsynth,buildandrelease,catchy,highenergy",
"moombahton,pitchedvocal,bouncybass,club,infectious",
"Pakistanifolkelectronic,dhol,harmonium,malevocal,driving",
"Sufihouse,tablaloop,devotionalchant,deepbass,hypnotic",
"bhangraclub,tumbi,synthstabs,upbeat,danceable",
"dreampop,airyfemalevocal,reverbguitar,slow,intimate",
"indiefolk,fingerpickedguitar,closemicvocal,fragile,warm",
"ambientpop,layeredharmonies,softsynths,cinematic,melancholic",
"Frenchelectro,grittybass,quirkyvocalsample,EdBanger,punchy",
"electronichiphop,choppedrapvocal,distortedsynth,club,raw",
"technofunk,analogbleeps,tightdrums,playful,mechanical",
"bigbeat,breakbeat,filteredsynth,90srave,euphoric",
"progressivehouse,chunkybass,gatedpad,hypnotic,driving",
"electronica,cinematicstrings,rollingbeat,emotive,widescreen",
"indiepop,falsettovocal,drivingbass,brightsynth,catchy",
"psychedelicpop,shimmeringguitar,layeredharmonies,upbeat,summery",
"electropop,punchykick,handclaps,hookychorus,polished",
"electrohouse,distortedbass,shoutyvocal,dirty,club",
"fidgethouse,choppedsample,wobblinglead,sweaty,relentless",
"techno,overdrivenkick,sirensynth,raw,peaktime",
"hiphopbluegrass,banjo,fiddle,rapverse,breakbeat",
"countryrap,acousticguitar,harmonychorus,stomping,gritty",
"Americanahiphop,dobro,uprightbass,turntablecuts,outlaw",
"glitchhop,midtempo,distortedbass,hardwarefeel,epic",
"electro,choppeddrums,atmosphericbuild,dramatic,cinematic",
"bassmusic,swungrhythm,metallicpercussion,hypnotic,powerful",
"bigroomhouse,festivaldrop,brasssynth,energetic,club",
"dancehallhouse,upbeat,pitchedvocal,tropical,bouncy",
"electrohouse,hardkick,sirenlead,peaktime,explosive",
"darktrap,muffled808,whisperedvocal,eeriebell,sparse",
"lo-fihiphop,dustysample,vinylcrackle,melancholic,slow",
"drill,slidingbass,clippedhats,menacing,minimal",
"arenapoprock,stompingdrums,layeredvocals,anthemicchorus,huge",
"electronicrock,synthbass,handclaps,triumphant,radioready",
"altrock,bigreverb,gangvocals,cinematicbuild,powerful",
"UKgarage,choppedvocalsample,warmbass,steeldrum,melancholic",
"samplebasedhouse,dustypiano,shufflinghats,intimate,latenight",
"electronic,reverbsoakedvocal,subbass,spacious,emotional",
"Jerseyclub,bedsqueaksample,choppedvocal,rapidkickpattern,club",
"basshouse,tripletstabs,pitchedchant,highenergy,sweaty",
"clubedit,spedvocal,heavylowend,relentless,dance",
"baroquefolk,harp,quirkysopranovocal,chamberstrings,intricate",
"chamberpop,harpsichord,storytelling,ornatearrangement,delicate",
"folk,pluckedharp,warmroom,longform,hypnotic",
"industrialbass,grindinglowend,distortedvocal,halftime,dark",
"experimentalelectronic,metallicpercussion,cinematictension,abrasive",
"technobasshybrid,modulardrones,heavykick,relentless,sinister",
"electro,distortedbass,discosample,compresseddrums,Frenchtouch",
"electrohouse,filteredloop,gatedsynth,gritty,anthemic",
"nudisco,vocodervocal,slapbass,analogwarmth,danceable",
"Indianelectronica,tabla,breakbeat,sitar,cinematic",
"Asianunderground,drumandbass,bansuriflute,fusion,layered",
"downtempofusion,indianstrings,deepbass,meditative,lush",
"synthwave,80sdrummachine,vocodervocal,neon,driving",
"outrun,gatedreverbsnare,analogbass,retro,cinematic",
"electro,grittysawlead,slowbuild,nocturnal,atmospheric",
"WestCoasthiphop,jazzysample,funkybass,denseflow,cinematic",
"consciousrap,livedrums,soulvocalchop,layered,storytelling",
"trapsoul,minimalbeat,doubletimeflow,introspective,tense",
"hyperpop,pitchedvocal,glitchysynth,distorted808,chaotic",
"glitchpop,stutteringedits,brightsupersaw,playful,loud",
"electronicpop,choppedvocal,abrasivebass,quirky,futuristic",
"riddimdubstep,mechanicalbass,triplets,aggressive,heavy",
"brostep,screechinglead,hugedrop,festival,relentless",
"basshouse,wobblinglowend,punchykick,dark,club",
"grime,cheekyfemaleMC,chiptunesynth,sparsebeat,UK",
"UKhiphop,8bitmelody,bassline,rapidflow,playful",
"electrogrime,distortedbass,shoutedhook,gritty,energetic",
"synthwave,analogarpeggio,retrodrums,cinematic,nostalgic",
"darksynth,pulsingbass,neonlead,chase,tense",
"80ssoundtrack,gatedsnare,warmpads,hopeful,widescreen",
"numetal,rapverse,screamingchorus,turntablescratch,heavy",
"alternativerock,electronictexture,layeredvocals,anthemic,angsty",
"raprock,droptunedriff,programmeddrums,dramatic,tight",
"electropop,choppedvocal,complextrobass,brightsynth,euphoric",
"dancepop,funkyguitar,discostrings,upbeat,polished",
"electronic,sidechainedchords,bigdrop,festival,joyful",
"Frenchelectropop,breathyfemalevocal,quirkysynth,playful,stylish",
"indieelectronic,filteredguitar,softbass,intimate,hazy",
"synthpop,retrodrummachine,layeredharmonies,bittersweet,dreamy",
"bigbeat,funkybreaks,samplecollage,upbeat,playful",
"electronic,filtereddiscoloop,punchydrums,club,retro",
"downtempo,jazzykeys,vinylsample,groovy,cinematic",
"Frenchelectro,filtereddisco,vocodervocal,crunchybass,dance",
"electroclash,stutteringguitar,minimalbeat,ironic,stylish",
"synthpop,choppedvocal,warmanalog,hypnotic,modern",
"dubsteprock,liveguitar,heavybassdrop,screamedvocal,energetic",
"electronicrock,wobblingsynth,drumsandbasshybrid,festival,loud",
"bassmusic,punkvocal,grittyriff,explosive,anthemic",
"EdBangerelectro,grittyfunk,distortedbass,choppedsample,dirty",
"electronicfunk,talkbox,tightdrums,retro,playful",
"breakbeat,crunchysynth,moviesample,raw,kinetic",
"deephouse,warmchords,soulfulvocal,organicpercussion,groovy",
"UKhouse,jazzykeys,shufflinghats,intimate,latenight",
"melodichouse,filteredvocal,softbass,uplifting,sunset",
"ambienthouse,dubdelay,spokensample,floatingpads,longform",
"psychedelicambient,tapeloops,bubblingsynth,hypnotic,spacious",
"dubtechno,warmbass,fieldrecording,drifting,meditative",
"bhangra,dholloop,tumbi,hiphopbeat,Punjabivocal",
"UKbhangra,synthstabs,rapfeature,upbeat,club",
"folkbhangra,algozaflute,drivingrhythm,festive,danceable",
"bigbeat,breakbeat,punkvocal,acidsynth,rave",
"breakbeathardcore,distortedbass,shoutedhook,relentless,loud",
"electropunk,sirenlead,heavydrums,aggressive,kinetic",
"antifolk,piano,quirkyvocal,playfulphrasing,intimate",
"chamberpop,strings,storytelling,bittersweet,warm",
"pianoballad,closemicvocal,oddmeter,delicate,live",
"downtempo,warmanalogsynth,breathyvocal,melancholic,lush",
"synthpop,pulsingbass,layeredpads,bittersweet,widescreen",
"electronic,arpeggiatedlead,softdrums,introspective,glacial",
"indiedance,60spopmelody,softfemalevocal,strings,nostalgic",
"dreampop,drummachine,janglingguitar,wistful,chic",
"electronicpop,sampledvocal,discobass,warm,elegant",
"EdBangerelectro,distortedbass,orchestralstab,glitchedit,aggressive",
"electrohouse,choppedvocal,grittylead,compressed,frantic",
"Frenchtouch,filtereddisco,heavykick,dramatic,cinematic",
"darkbass,halftime,glitchypercussion,cavernoussub,ominous",
"experimentalbass,metallictextures,distorted808,tense,sparse",
"neurohop,swungdrums,eeriemelody,heavy,cinematic",
"melodicfuturebass,brightchords,airyvocalchop,emotionaldrop,wide",
"electronicpop,Jpopinfluence,glidingsynth,crispdrums,hopeful",
"chilltrap,softpiano,pitchedvocal,dreamy,intimate",
"Frenchelectro,indierockguitar,drivingbass,gritty,kinetic",
"electropop,deadpanvocal,analogsynth,punchy,stylish",
"nudisco,funkyriff,livedrums,upbeat,danceable",
"quirkyelectro,playfulsynth,choppedvocal,funky,unpredictable",
"electronicfunk,distortedbass,handclaps,retro,humorous",
"technopop,melodicbleeps,tightdrums,eccentric,danceable",
"brostep,growlingbass,choppedvocal,hugedrop,aggressive",
"basshouse,pitchedvocal,distortedlead,festival,relentless",
"futuregarage,soulfulvocal,subbass,emotional,spacious",
"electrorock,discopunk,livedrums,filteredsynth,driving",
"mashupedit,funkybass,cowbell,dancefloor,kinetic",
"synthrock,vocoder,tightgroove,retro,anthemic",
"drumandbass,rollingbreakbeat,bigsynthlead,energetic,dancefloor",
"liquiddrumandbass,soulfulvocal,warmbass,lush,emotional",
"neurofunk,distortedbass,tightdrums,dark,relentless",
"riddimdubstep,metallicbass,triplets,aggressive,hugedrop",
"dubstep,wonkylead,choppedvocal,festival,heavy",
"bassmusic,glitchyedits,screechingsynth,chaotic,loud",
"UKgarage,shuffledhats,choppedvocal,warmsub,latenight",
"bassline,bouncysynth,pitchedvocal,club,energetic",
"deephouse,jazzychord,softvocal,groovy,intimate",
"harddance,euphoricsynth,pitchedvocal,fastkick,rave",
"hyperpop,distortedbass,glitchedit,brattyhook,chaotic",
"hardstyle,reversebass,soaringmelody,anthemic,intense",
"psychedelicpop,phasedguitar,warmbass,falsetto,hypnotic",
"neopsych,flangeddrums,analogsynth,dreamy,groovy",
"indiepop,lushreverb,layeredharmonies,melancholic,shimmering",
"indierock,highmalevocal,reverbguitar,bigdrums,anthemic",
"alternativerock,shimmeringriff,drivingbass,euphoric,widescreen",
"postrockpop,delayedguitar,layeredbuild,emotional,cinematic",
"Mongolianfolkmetal,throatsinging,morinkhuur,gallopingdrums,heavy",
"folkmetal,overtonechant,distortedguitar,horseheadfiddle,epic",
"nomadicmetal,tribalpercussion,melodicriff,cinematic,aggressive",
"artrock,deadpanvocal,angularguitar,analogsynth,tight",
"indieelectro,clippeddrums,wirybass,quirky,stylish",
"newwave,monotonevocal,handclaps,punchy,danceable",
"alternativepop,ukulele,rapidrapverse,bigdrums,anthemic",
"electropop,layeredvocal,synthbass,dramatic,hooky",
"indierock,piano,screamedbridge,dynamic,heartfelt",
"liquiddrumandbass,soulfulvocal,warmbass,rollingbreaks,uplifting",
"drumandbass,sampledsoul,crispdrums,cinematic,emotional",
"jungle,choppedbreak,deepsub,atmospheric,nostalgic",
"electrotechno,hardanalogbass,vocoder,relentless,raw",
"techno,distortedkick,acidline,dark,driving",
"electroclash,grittysynth,shoutedvocal,neon,energetic",
"melodictechno,emotionalpiano,rollingbass,cinematic,patient",
"deephouse,livestrings,softkick,melancholic,expansive",
"electronic,arpeggiatedsynth,layeredbuild,hopeful,widescreen",
"Frenchelectro,italodisco,filteredbass,vocoder,retro",
"nudisco,funkyguitar,stringstabs,upbeat,stylish",
"synthpop,analogarp,falsettovocal,neon,danceable",
"cinematicelectronic,orchestralswell,glitchpercussion,dramatic,dark",
"triphop,moodypiano,sampledvocal,slowbeat,atmospheric",
"ambientbass,deepsub,sparsemelody,introspective,spacious",
]
# Music description pool (genre/style only). Used as the base prompt for the
# LM composer to generate dynamic English lyrics + caption.
SAMPLE_QUERY_POOL = [
    "a dreamy lo-fi chill song about midnight study sessions",
    "a nostalgic lo-fi jazz track about rain against a window",
    "a warm lo-fi hip-hop beat about a quiet cozy evening",
    "a mellow lo-fi chillhop tune about walking through autumn leaves",
    "a dreamy lo-fi ambient song about floating under starlight",
    "a soulful lo-fi song about old photographs and memories",
    "a melancholic indie track about lost love and rainy cities",
    "an energetic synthwave song about night driving through neon streets",
    "a gentle acoustic ballad about grandmother's garden",
    "a powerful anthem about overcoming adversity and rising up",
]
# ---------------------


def wait_for_health(session, host, port, timeout=60):
    base = f"http://{host}:{port}"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = session.get(f"{base}/health", timeout=5)
            if r.status_code == 200:
                return base
        except requests.RequestException:
            pass
        time.sleep(1)
    raise SystemExit(f"ACE-Step API not reachable at {base} within {timeout}s")


def submit(session, base, prompt, duration, model, inference_steps,
           lm_model_path, lyrics=""):
    payload = {
        "prompt": prompt,
        "lyrics": lyrics,
        "audio_duration": duration,
        "model": model,
        "inference_steps": inference_steps,
        "thinking": True,
        "vocal_language": VOCAL_LANGUAGE,
    }
    if lm_model_path:
        payload["init_llm"] = True
        payload["lm_model_path"] = lm_model_path
    resp = session.post(
        f"{base}/release_task",
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["data"]["task_id"]


def _llm_complete(system: str, user: str, timeout=LLM_TIMEOUT):
    """Call the local LLM server (OpenAI-compatible); return assistant text.

    Returns "" on any failure.
    """
    url = f"{LLM_HOST}/v1/chat/completions"
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": LLM_MAX_TOKENS,
        "temperature": 0.8,
        # FAST (QWEN35-4B) is a reasoning model that writes its real output
        # inside a long reasoning_content stream and leaves `content` empty,
        # which leaks "Thinking Process" text into the lyrics. Disable reasoning
        # so the answer comes straight back in `content`.
        "reasoning_effort": "none",
    }
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        if resp.status_code in (401, 403):
            print(f"    [llm] key rejected (HTTP {resp.status_code})")
            return ""
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]["message"]
        # With reasoning disabled, the answer is in `content`. FAST-style models
        # still sometimes return it in reasoning_content, so prefer that too.
        reason = choice.get("reasoning_content", "") or ""
        body = choice.get("content", "") or ""
        text = reason if reason.strip() else body
        return text.strip()
    except requests.RequestException as e:
        print(f"    [llm] request error: {e}")
        return ""


def _strip_reasoning(text: str) -> str:
    """Return clean lyric lines from the model output.

    With reasoning disabled (reasoning_effort=none) the model returns the
    answer directly in `content`, so this just strips any stray section labels
    or thinking artifacts that might still leak through.
    """
    import re
    if not text:
        return ""

    def is_lyric_line(s: str) -> bool:
        if not s:
            return False
        if re.match(r"^(V\d|Verse|Chorus|Bridge|Outro|Intro|Drop|Hook)\b",
                    s, re.IGNORECASE):
            return False
        if re.match(r"^V\d:", s, re.IGNORECASE):
            return False
        if re.match(r"^\[.*\]$", s):  # [Verse] style tags
            return False
        if re.match(r"^\*.*\*$", s):  # lone "*...**" marker line
            return False
        if re.match(r'^"[^"]*"\.$', s):  # quoted sentence fragment
            return False
        if re.match(r"^\(.*\)$", s):  # (meta note) parenthetical line
            return False
        meta = ("Focus|Imagery|Goal|Lines|Tone|Style|Genre|Language|Draft|"
                "Refine|Review|Structure|Constraint|Determine|Analyze|Step|"
                "Drafting|Refining|Check|Reviewing|New|Final|Revised|Revision|"
                "Clean|Polish|Draft lines|Check constraints|DO NOT|Do NOT|"
                "NO section|Format:|Single blank|English only|Output ONLY|"
                "Length:|Content:|Role:|Task:|Constraints|Style:|Language:|"
                "Output:|Reasoning:|Thinking|Okay|Wait|Let's|Actually|But the|"
                "So I|However|Usually|Re-reading|Looking at|Hypothesis")
        if re.match(r"^(" + meta + r")\b", s, re.IGNORECASE):
            return False
        if re.match(r"^(\d+\.\s*)?[A-Za-z ]+:[ ]", s):  # "Key: value" echo
            return False
        return True

    raw_lines = text.split("\n")
    kept = [re.sub(r"^[*_]+\s*", "", r.strip()).rstrip("*:")
            for r in raw_lines if is_lyric_line(r.strip())]
    kept = [l for l in kept if l]
    return "\n".join(kept).strip()


def generate_english_lyrics_llm(music_prompt):
    """Generate singable English lyrics from the music style prompt via local LLM.

    The genre/style prompt (PROMPT_POOL entry) is fed directly to FAST so the
    lyrics match the song's style, with a variety-boosting instruction so each
    track's lyrics stay original and unexpected. Returns (caption, lyrics) or
    raises SystemExit.
    """
    system = (
        "Write song lyrics. Output ONLY the lyrics. No thinking. No explanation.\n"
        "Write exactly 14 lyric lines: 6 lines, blank line, 6 lines, blank line, "
        "2 lines.\n"
        "No tags. No brackets. No asterisks. No section names. No 'Line 1' text.\n"
        "Each line is one line of a song. English only.\n"
        "Start with the first lyric line immediately. No intro.\n\n"
        "Example format:\n"
        "Sunlight dancing on the water\n"
        "We're running free like the wind\n"
        "Music carrying us together\n"
        "This moment is the only thing\n"
        "Real\n"
        "Sing it loud, sing it true\n"
        "Let the rhythm come through\n"
        "Feel the beat inside your soul\n"
        "Let the music take control\n"
        "Higher now\n"
        "We are one\n"
        "Never done\n"
        "So much more")
    user = (f"Song style: {music_prompt}\n\n"
            f"Write 14 new song lyric lines in this style. First line: ")
    text = _llm_complete(system, user)
    if not text:
        raise SystemExit("No response from local LLM for lyrics")
    lyrics = _strip_reasoning(text)
    if not lyrics:
        raise SystemExit("No lyric lines extracted from local LLM output")
    return music_prompt, lyrics


def poll(session, base, task_id, interval=3, timeout=900):
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = session.post(
            f"{base}/query_result",
            json={"task_id_list": [task_id]},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()["data"][0]
        status = data["status"]
        if status == 1:
            import json
            result = json.loads(data["result"])
            return result[0]
        if status == 2:
            raise SystemExit(f"Task {task_id} failed: {data}")
        time.sleep(interval)
    raise SystemExit(f"Task {task_id} timed out after {timeout}s")


def download(session, base, file_url, out_path):
    url = file_url if file_url.startswith("http") else f"{base}{file_url}"
    resp = session.get(url, stream=True, timeout=300)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            if chunk:
                f.write(chunk)
    return out_path


def free_space_gb(path):
    return shutil.disk_usage(path).free / 1e9


def write_id3_tags(path, title, artist, album, date):
    """Write ID3 tags to an mp3 using Mutagen (proper library, no byte hacking).

    Sets TIT2 (title), TPE1 (artist), TALB (album), TRDA (date). Returns True
    on success, False if the file could not be tagged.
    """
    try:
        from mutagen.mp3 import MP3
        from mutagen.id3 import ID3, TIT2, TPE1, TALB, TDRC
        try:
            audio = MP3(path)
        except Exception:
            audio = ID3(path)
        audio["TIT2"] = TIT2(encoding=3, text=title)
        audio["TPE1"] = TPE1(encoding=3, text=artist)
        audio["TALB"] = TALB(encoding=3, text=album)
        audio["TDRC"] = TDRC(encoding=3, text=date)
        audio.save(path, v2_version=4)
        return True
    except Exception:
        return False


def cleanup_oldest(outdir, min_free_gb):
    files = sorted(
        (os.path.join(outdir, f) for f in os.listdir(outdir)
         if os.path.isfile(os.path.join(outdir, f))),
        key=os.path.getmtime,
    )
    for f in files:
        os.remove(f)
        print(f"  cleanup: removed {f}")
        if free_space_gb(outdir) >= min_free_gb:
            break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--outdir", default="./lofi")
    ap.add_argument("--duration", type=int, default=300,
                    help="target song length in seconds (10-600)")
    ap.add_argument("--min_free_gb", type=float, default=2.0,
                    help="stop+cleanup when free space drops below this")
    ap.add_argument("--sleep-between", type=float, default=2.0)
    args = ap.parse_args()

    if not LLM_API_KEY:
        print("ERROR: LLM_API_KEY is not set.", file=sys.stderr)
        print("Create a .env file with at least:", file=sys.stderr)
        print("  LLM_API_KEY=sk-your-key-here", file=sys.stderr)
        print("LLM_HOST, LLM_MODEL, and LM_MODEL_PATH can also be set there.",
              file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.outdir, exist_ok=True)
    session = requests.Session()
    base = wait_for_health(session, args.host, args.port)
    print(f"Health OK at {base}")
    print(f"Infinite generation: ~{args.duration}s tracks -> {args.outdir}")
    print("Press Ctrl+C to stop.")

    count = 0
    try:
        while True:
            count += 1
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            # Get English lyrics from the FAST local LLM first, then submit
            # to the music API with them. The genre/style prompt drives the
            # song; the same style also gives FAST a theme to match the lyrics.
            music_prompt = random.choice(PROMPT_POOL)
            caption, lyrics = generate_english_lyrics_llm(music_prompt)
            print(f"\n[{count}] Submitting [vocal]: {music_prompt[:80]} "
                  f"(target {args.duration}s) (English lyrics confirmed)")
            print(f"  lyrics:\n" +
                  "\n".join(f"    {line}" for line in lyrics.split("\n")))
            try:
                task_id = submit(session, base, caption, args.duration,
                                 MODEL, INFERENCE_STEPS, LM_MODEL_PATH,
                                 lyrics)
                result = poll(session, base, task_id)
                file_url = result.get("file", "")
                metas = result.get("metas", {})
                actual_dur = metas.get("duration", "?")

                out_path = os.path.join(args.outdir, f"lofi_{stamp}.mp3")
                download(session, base, file_url, out_path)
                size_mb = os.path.getsize(out_path) / 1e6
                # Write mp3 tags from the result metadata when available.
                tag_title = caption
                tag_artist = "ACE Step RMCCURDY.COM"
                tag_album = metas.get("album") or "AceStep Session"
                if write_id3_tags(out_path, tag_title, tag_artist,
                                  tag_album, stamp[:4]):
                    print(f"  tagged: title='{tag_title}' artist='{tag_artist}'")
                print(f"  saved -> {out_path} ({size_mb:.2f} MB) "
                      f"actual_duration={actual_dur}s")

                if free_space_gb(args.outdir) < args.min_free_gb:
                    print(f"Low disk ({free_space_gb(args.outdir):.1f} GB), "
                          f"cleaning oldest files...")
                    cleanup_oldest(args.outdir, args.min_free_gb)
            except requests.RequestException as e:
                print(f"  ERROR: {e}. Retrying in 5s...")
                time.sleep(5)
            time.sleep(args.sleep_between)
    except KeyboardInterrupt:
        print(f"\nStopped after {count} tracks.")


if __name__ == "__main__":
    main()
