// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
import { ORIGINS, STANDARD, THEMES, newFilter, newGroup, readExpression, suggest, usedIn, uses, writeExpression, written } from './logic.js';
import { findSecret } from './crypto.js';
import * as place from './place.js';
import { qr } from './qr.js';
import * as store from './store.js';

const { api } = store;
const TEXT = {
  da: {
    app: 'Navnefinder', tagline: 'Find et navn til barnet sammen. Stryg jer igennem de godkendte danske fornavne, og se, hvilke I begge kan lide.', how: 'I svarer ja, måske eller nej hver for sig. Når alle siger ja, er I enige. Ét nej fjerner navnet for alle.',
    nickname: 'Dit navn', gender: 'Hvad leder I efter?', boy: 'Drengenavn', girl: 'Pigenavn', both: 'Begge',
    start: 'Start en gruppe', 
    back: 'Tilbage', join: 'Deltag',
    swipe: 'Navne', search: 'Søg', lists: 'Status', filters: 'Regler', settings: 'Indstillinger',
    no: 'Nej', maybe: 'Måske', yes: 'Ja', undo: 'Fortryd', left: 'Navne tilbage: {n}',
    unisex: 'Unisex', latest: '{n} børn i {year}', latest_low: 'under 3 børn i {year}', total: '{n} siden {year}', never: 'under 3 børn om året siden {year}', match: 'I er enige om {name}!', agree: 'I er enige!', agree_on: 'Videre', agree_all: 'Se alle, I er enige om',
    look: 'Udseende', look_tape: 'Navnebånd', look_clean: 'Enkelt', look_soft: 'Blødt', light: 'Lyst eller mørkt', light_auto: 'Automatisk', light_light: 'Lyst', light_dark: 'Mørkt', look_hint: 'Gælder kun på denne enhed.',
    surname: 'Efternavn på kortene', surname_hint: 'Se, hvordan navnene passer til jeres efternavn. Det bliver ikke sendt nogen steder.', buzz: 'Vibrer, når jeg svarer', loading: 'Henter navne …',
    empty: 'Ikke flere navne', empty_text: 'Løsn filtrene for at se flere navne, eller se under Status, hvad I er nået frem til.', empty_other: 'Du har svaret på alle de navne, filtrene viser. {name} kan løsne filtrene, hvis I vil se flere. Under Status kan du se, hvad I er nået frem til.',
    edit_filters: 'Ret regler', invite_hint: 'Du er alene i gruppen. Invitér din partner, så I kan få fælles navne.',
    matches: 'Alle siger ja', matches_none: 'Når alle i gruppen siger ja til et navn, står det her.',
    possible: 'Ja eller måske fra alle', my_yes: 'Mine ja', my_maybe: 'Mine måske', wait_yes: 'Mine ja, venter på de andre', wait_maybe: 'Mine måske, venter på de andre', out: 'Valgt fra', out_hint: 'Ét nej er nok til at vælge et navn fra for alle.',
    none: 'Ingen endnu.', waiting: 'Navne, andre kan lide, og som du ikke har svaret på endnu: {n}. Du kan se deres svar, når du selv har svaret.', me: 'Dig', withdrawn: 'trak svaret tilbage', close: 'Luk', change: 'Skift svar for {name}', no_answer: 'Intet svar',
    show_all: 'Vis alle {n}',
    order: 'Rækkefølge', random: 'Tilfældig', popular: 'Populære', smart: 'Smart', alphabet: 'Alfabetisk', order_alphabet: 'Fra A til Å. Navne, de andre kan lide, kommer, når det bliver deres tur.', alphabet_gaps: 'Der vil være huller i alfabetet: De navne, du ikke ser, har de andre fået, og du får dem, hvis de kan lide dem. I laver altså ikke dobbeltarbejde, selv om flere vælger alfabetisk.',
    search_hint: 'Søg efter et navn', only_open: 'Kun navne uden svar', show_all_names: 'Vis alle navne', show_all_hint: 'Også dem, gruppens filtre skjuler.', found: 'Navne: {n}', nothing_found: 'Ingen navne passer til søgningen.', not_approved: '»{name}« er ikke på listen over godkendte fornavne. Det skal godkendes af Familieretshuset, før I kan bruge det.', approved_girl: '»{name}« er kun godkendt som pigenavn, og I leder efter drengenavne.', approved_boy: '»{name}« er kun godkendt som drengenavn, og I leder efter pigenavne.', hidden_name: '»{name}« findes, men er skjult af dine valg herover.', jump: 'Gå til bogstav', more: 'Vis flere',
    order_random: 'Navnene kommer i tilfældig rækkefølge.', order_popular: 'Navnene kommer i tilfældig rækkefølge, men jo flere børn der har fået et navn i den valgte periode, jo større er chancen for, at det kommer snart. Sjældne navne dukker også op ind imellem.',
    order_smart: 'Flest navne, der ligner dem, I har sagt ja og måske til: lyd, længde, popularitet og oprindelse. Bliver bedre, jo flere I svarer på. Nogle tilfældige navne er altid med.',
    reveal: 'Hvornår kan I se hinandens svar?', reveal_after: 'Når man selv har svaret', reveal_after_hint: 'Så påvirker I ikke hinanden.',
    reveal_always: 'Altid', reveal_always_hint: 'Også mens I vælger.', reveal_never: 'Aldrig', reveal_never_hint: 'Kun de navne, I er enige om.',
    reveal_all: 'Gælder for alle i gruppen, og kun du kan ændre det.', reveal_other: 'Gælder for alle i gruppen, og {name} bestemmer det.', saved: 'Gemt', others: 'De andre kan lide',
    info: 'Om {name}', t_origin: 'Oprindelse', t_popularity: 'Popularitet', t_answers: 'Svar',
    origin_unknown: 'Ukendt oprindelse', unsourced: 'Oprindelsen er foreslået af AI og har ingen kilde endnu.', no_origin: 'Vi har ingen oplysninger om navnets oprindelse.', form_of: 'Form af {name}', about_base: 'Om {name}', source_at: 'Kilde: {site}', only_english: 'Findes kun på engelsk.', retold: 'Kort gengivet på dansk af AI.',
    no_births: 'Færre end 3 børn om året har fået navnet siden {year}.', boys: 'Drenge', girls: 'Piger', under3: 'under 3',
    table: 'Vis som tabel', year: 'År', drag_hint: 'Træk fingeren hen over grafen for at se hvert år.',
    o_nordic: 'Nordisk', o_germanic: 'Germansk og engelsk', o_hebrew: 'Hebraisk', o_greek: 'Græsk', o_latin: 'Latin', o_romance: 'Fransk, italiensk, spansk', o_celtic: 'Keltisk', o_slavic: 'Slavisk', o_baltic: 'Finsk, baltisk, ungarsk', o_albanian: 'Albansk', o_greenlandic: 'Grønlandsk', o_arabic: 'Arabisk', o_persian: 'Persisk og kurdisk', o_turkic: 'Tyrkisk', o_indian: 'Indisk', o_eastasian: 'Østasiatisk', o_african: 'Afrikansk', births_hint: 'Danmarks Statistik oplyser kun tal på 3 eller flere om året. Lavere tal tæller som 0.', show_n: 'Vis navne ({n})', show_none: 'Ingen navne passer',
    p_year: 'I {year}', p_ten: 'Seneste 10 år', p_all: 'Siden {year}',
    filter_title: 'Filtre', add_filter: 'Tilføj betingelse', 
    add_group: 'Tom parentes', 
    join_all: 'alle (og)', join_any: 'mindst ét (eller)', join_one: 'præcis ét', c_all: 'og', c_any: 'eller', only_one: 'præcis ét af', paren: 'Parentes',
    by_typing: 'Skriv det selv i stedet', by_tapping: 'Tryk i stedet for at skrive', typed: 'Udtryk', typed_example: '(Kun korte navne OG Kun nordiske navne) ELLER Skjul sjældne navne', typed_hint: 'OG går forud for ELLER, hvis der ikke er parenteser. Præcis ét af skal have en parentes: præcis ét af (det ene ELLER det andet). Enter vælger det første forslag.', x_midway: 'Vælg herunder, eller skriv videre.', x_unknown: 'Der er ikke noget filter, der hedder »{what}«.', x_loop: '»{what}« kan ikke bruges her, for så ville filteret indgå i sig selv.', x_missing: 'Der mangler et filter efter »{what}«.', x_operator: 'Der mangler OG eller ELLER før »{what}«.', x_unclosed: 'Parentesen bliver ikke lukket: »{what}«.', x_unopened: 'Der er en ) for meget: »{what}«.', x_one: 'Der skal være en parentes efter præcis ét af: »{what}«.', x_big: 'Udtrykket er for langt.', tap_hint_simple: 'Tryk på en betingelse eller et OG/ELLER for at ændre det.', composite: 'Sammensatte filtre', composite_new: 'Nyt sammensat filter', composite_none: 'Et sammensat filter sætter andre filtre sammen med og, eller og parenteser, fx (korte navne OG nordiske navne) ELLER mit eget.', composite_first: 'Hvilket filter skal være det første?', add_use: 'Tilføj filter', in_use: 'Filteret bruges i »{name}«. Fjern det der først.', tap_hint: 'Tryk på et filter, et OG/ELLER eller en parentes for at ændre det.', add_inside: 'Tilføj i parentesen', how_join: 'Hvor mange skal passe?', join_scope: 'Gælder alle på samme niveau. Skal kun de to høre sammen, så sæt dem i parentes:', pair: 'Sæt de to i parentes', pair_with: 'Sæt i parentes med …', remove_group: 'Fjern parentes og indhold', unwrap: 'Ophæv parentes', move: 'Flyt til …', outside: 'Yderst', too_many: 'Der er ikke plads til flere betingelser.',
    own: 'Enkle filtre',
    progress: 'Hvor langt er I?', pool_all: 'Alle navne', pool_mine: 'Med filtre', p_agreed: 'Enige om', p_ruled_out: 'Valgt fra', p_partly: 'Mangler svar fra nogen', p_untouched: 'Ikke set endnu', settled: '{percent} afklaret: {done} af {total} navne', left_chart: 'Navne tilbage', forecast: 'Forventet', on_day: '{day}: {n} tilbage',
    eta: 'I afklarer omkring {rate} navne om dagen. Med den fart er I igennem om {time}, omkring {date}.', eta_few: 'Når I har afklaret 20 navne, kan vi regne ud, hvornår I er færdige.', eta_idle: 'I har ikke afklaret navne den seneste uge, så vi kan ikke regne ud, hvornår I er færdige.', eta_done: 'I er igennem alle navnene!', eta_far: 'Med den fart tager det over 5 år. Filtre gør listen kortere.',
    swiping: 'Du har {n} navne tilbage, cirka {time} foran skærmen med jeres fart på {pace} sekunder pr. navn.', u_minute: ['minut', 'minutter'], u_hour: ['time', 'timer'], u_day: ['dag', 'dage'], u_week: ['uge', 'uger'], u_month: ['måned', 'måneder'], u_year: ['år', 'år'],
    must: 'Skal', must_not: 'Må ikke', not: 'IKKE', remove: 'Fjern', alone: '{n} navne alene', not_filled: 'Ikke udfyldt', done: 'Færdig',
    f_births: 'Antal børn', f_length: 'Længde', f_starts: 'Starter med', f_ends: 'Slutter på', f_contains: 'Indeholder', f_origin: 'Oprindelse', f_unisex: 'Unisexnavn', f_accents: 'Accenter og særlige bogstaver', f_double: 'Dobbeltnavn',
    h_unisex: 'Godkendt til både drenge og piger.', h_accents: 'Andre bogstaver end a til å, fx é eller ü.', h_double: 'Med bindestreg eller mellemrum, fx Anne-Marie.', h_text: 'Skil flere muligheder med komma. Så er én af dem nok, fx a, el.', h_origin: 'Er flere valgt, er én af dem nok. Mange sjældne navne har ingen kendt oprindelse.',
    span_1: 'I {year}', span_n: 'Seneste {n} år', span_all: 'Siden {year}', period: 'Periode', counted: 'Tæl børn', c_total: 'I alt', c_every: 'Hvert år', c_some: 'Mindst ét år',
    ch_total: 'Alle årene lagt sammen.', ch_every: 'Tallet skal passe i hvert eneste af årene.', ch_some: 'Tallet skal passe i mindst ét af årene.',
    least: 'Mindst', most: 'Højst', scale: 'Hvad er højt og lavt?', scale_intro: 'Det mest populære navn, nummer 10 og så videre, {period}:', scale_every: 'Tallet er navnets laveste år.', scale_some: 'Tallet er navnets højeste år.', scale_used: 'Kun {n} navne har et tal over 0.', nr: 'Nr. {rank}',
    letters: 'Fra {min} til {max} bogstaver', letters_same: 'Præcis {min} bogstaver', from: 'Fra', to: 'Til',
    s_between: '{min} til {max} børn', s_least: 'mindst {min} børn', s_most: 'højst {max} børn', s_total: 'i alt', s_every: 'hvert år', s_some: 'i mindst ét år', or: 'eller',
    invite: 'Invitér', share: 'Del link', copied: 'Kopieret', 
    share_text: 'Vil du finde et navn sammen med mig?', members: 'I gruppen', voted: 'Vurderet: {n}', you: 'dig',
    looking_for: 'Vi leder efter', looking_hint: 'Gælder for alle i gruppen, og alle kan ændre det.', language: 'Sprog', leave: 'Forlad gruppen',
    leave_sure: 'Dine svar bliver slettet på serveren, og alt fra gruppen på telefonen. Gem gruppen i en fil først, hvis du vil beholde dem eller fortsætte i en ny gruppe.', leave_owner: 'Dine svar bliver slettet på serveren, og alt fra gruppen på telefonen. {name} bestemmer derefter i gruppen. Gem gruppen i en fil først, hvis du vil beholde dine svar eller fortsætte i en ny gruppe.', leave_last: 'Du er den sidste, så hele gruppen og alle svar bliver slettet på serveren og telefonen. Gem gruppen i en fil først, hvis du vil beholde dem.',
    source: 'Navnene kommer fra Familieretshusets liste over godkendte fornavne. Dette er vores egen udgave, ikke den officielle liste.',
    source_link: 'Se den officielle liste', source_date: 'Vores liste er sidst opdateret {date}.', source_top: 'Popularitet: Danmarks Statistik, navne til nyfødte. Oprindelse: Wikipedia og Wiktionary, forkortet', code_link: 'Kildekode (fri software, AGPL)',
    own_new: 'Nyt enkelt filter', own_edit: 'Ret filteret', edit_own: 'Ret {name}', own_none: 'Et enkelt filter er dine egne betingelser, fx højst 4 bogstaver og slutter på a.', own_name: 'Navn på filteret (kan udelades)', own_first: 'Hvad skal navnene opfylde?',
    all_boy: 'Der er {total} godkendte drengenavne i alt. {left} er ubesvarede, og filtrene viser {n} af dem.', all_girl: 'Der er {total} godkendte pigenavne i alt. {left} er ubesvarede, og filtrene viser {n} af dem.', all_both: 'Der er {total} godkendte navne i alt. {left} er ubesvarede, og filtrene viser {n} af dem.',
    own_save: 'Gem filteret', delete_own: 'Slet filteret', delete_sure: 'Slette filteret?', gives: 'Filteret giver {n} navne alene.', hides: 'skjuler {n}', 
    std_rare: 'Skjul sjældne navne', std_rare_hint: 'Højst 3 børn i alt siden {first}', std_current: 'Kun navne i brug nu', std_current_hint: 'Mindst 3 børn i {latest}', std_common: 'Skjul de mest populære', std_common_hint: 'Over 100 børn i {latest}',
    std_short: 'Kun korte navne', std_short_hint: 'Højst 5 bogstaver', std_nordic: 'Kun nordiske navne', std_nordic_hint: 'Navne med kendt nordisk oprindelse', std_double: 'Skjul dobbeltnavne', std_double_hint: 'Fx Anne-Marie',
    std_accents: 'Skjul særlige bogstaver', std_accents_hint: 'Fx é, ü og ç', std_unisex: 'Skjul unisexnavne', std_unisex_hint: 'Godkendt til både drenge og piger',
    g_babies: 'Antal børn', g_rank: 'Placering', g_babies_chart: 'Børn, der har fået navnet {name}, {first}-{latest}', g_rank_chart: 'Placering for navnet {name}, {first}-{latest}', g_babies_hint: 'Danmarks Statistik oplyser kun tal på 3 eller flere om året.', g_rank_hint: 'Nr. 1 er årets mest brugte navn. Drenge og piger tælles hver for sig. År med under 3 børn ligger nederst med prikker, for der kendes placeringen ikke.',
    filters_alone: 'Filtrene bestemmer, hvilke navne der dukker op. De gælder også for dem, du inviterer, og kun du kan ændre dem. Du kan gøre det når som helst uden at miste svar.', filters_boss: 'Filtrene gælder for alle i gruppen, og kun du kan ændre dem. Du kan gøre det når som helst, uden at nogen mister svar.', filters_other: '{name} bestemmer filtrene, og de gælder for alle i gruppen. Rækkefølgen længere nede vælger du selv.', filters_start: 'Vælg, hvilke navne I vil se, eller gå bare videre. »Kun navne i brug nu« er slået til, fordi de fleste godkendte navne er meget sjældne. Filtrene gælder også for dem, du inviterer. Du kan altid ændre dem her under Regler uden at miste svar.',
    split: 'Rækkefølgen gælder kun for dig. I får først hver jeres del af navnene, så I ikke bruger tid på de samme. Undervejs får du også de navne, de andre kan lide, så I kan blive enige.', held: ' · {n} svar venter på forbindelse',
    gone: 'Ikke længere godkendt', gone_hint: 'Navnet er taget af listen over godkendte navne. Jeres svar er gemt og tæller igen, hvis det kommer tilbage.', text_waits: 'Teksten hentes, når der er forbindelse.', news: 'Navnelisten er opdateret. Nye navne: {added}. Udgået: {removed}. Jeres svar er gemt.',
    sync: 'Synkronisering', last_sync: 'Sidst synkroniseret', never_sync: 'aldrig', since_sync: 'Svar, der ikke er sendt endnu', other_unsent: 'Filtre eller valg venter også på at blive sendt.',
    advanced: 'Avancerede indstillinger', often: 'Synkronisér automatisk', every_1: 'Efter 10 navne eller 1 minut', every_5: 'Hvert 5. minut', every_15: 'Hvert kvarter', every_60: 'Hver time', every_1440: 'Én gang om dagen', every_null: 'Kun når jeg trykker', only_wifi: 'Kun på wi-fi', often_hint: 'Det sker også, når du forlader appen med svar, der ikke er sendt. De andres svar hentes samtidig.', sync_hint: 'Alle svar gemmes først på telefonen, så de aldrig går tabt uden net.', sync_now: 'Synkronisér nu', syncing: 'Synkroniserer …', no_contact: 'Der er ingen forbindelse lige nu.', not_saved: 'Browseren kan ikke gemme på telefonen, så hold appen åben, til alt er sendt.',
    lost: 'Serveren kender ikke længere denne telefon. Alle dine svar er stadig her. Brug en ny invitation eller din gendannelseskode, eller start en ny gruppe, så følger de med.', lost_new: 'Start en ny gruppe med mine svar',
    lost_removed: 'Du er ikke længere med i gruppen. Dine egne svar er stadig her, og du kan starte en ny gruppe med dem.',
    have_invitation: 'Jeg har en invitation', invitation: 'Link eller kode', invitation_hint: 'Indsæt linket, du har fået, eller skriv din gendannelseskode.', invitation_scan: 'Har du en QR-kode, så scan den med telefonens kamera. Den åbner her i appen.', go_on: 'Fortsæt', join_as: '{by} inviterer dig til at finde navn sammen. Du er {name}.', join_plain: 'Du er inviteret til at finde navn sammen. Du er {name}.', join_device: 'Log ind på denne enhed som {name}.', join_recovery: 'Velkommen tilbage, {name}.', join_here: 'Denne telefon er allerede logget ind i gruppen som {name}.', join_leaves: 'Denne telefon er allerede med i en gruppe. Den forlader den, hvis du fortsætter.', wrong_person: 'Er du ikke {name}? Så brug ikke linket, men bed om dit eget.',
    install_first: 'På iPhone skal appen først lægges på hjemmeskærmen', install_first_hint: 'Ellers skal du logge ind igen dér. Kopiér invitationen, læg appen på hjemmeskærmen, åbn den, og vælg “Jeg har en invitation”.', copy_invitation: 'Kopiér invitationen', join_anyway: 'Fortsæt her i Safari',
    invite_person: 'Invitér en person', invite_name: 'Personens navn', invite_may: 'Må invitere andre', invite_may_hint: 'Kan kun tilføje nye personer, ikke ændre eller fjerne nogen.', make_link: 'Lav link', link_for: 'Link til {name}', link_hint: 'Send det kun til {name}. Det virker én gang, til og med {date}, og den, der bruger det, er {name} i gruppen.', link_device: 'Åbn linket eller skan koden på den anden enhed inden for 15 minutter. Det virker én gang og giver adgang som dig.', copy_link: 'Kopiér link', show_qr: 'QR-kode', link_lost: 'Linket vises kun nu. Du kan altid lave et nyt.',
    invited_by: 'Inviteret af {name}',
    waiting_for: 'Inviteret, link gælder til {date}', waiting_none: 'Ikke med endnu', owner_is: 'Bestemmer i gruppen', may_invite: 'Må invitere', edit_person: 'Ret', new_link: 'Nyt link', new_link_sure: 'Den, der bruger linket, bliver {name} i gruppen og kan se alle {name}s svar. Lav kun et, hvis {name} har mistet sin telefon eller sit link. Fortsæt?', rename: 'Gem navnet', remove_person: 'Fjern fra gruppen', remove_sure: 'Fjern {name}? Navnet og alle svar fra {name} slettes for alle i gruppen. Det kan ikke fortrydes.', hand_over: 'Lad {name} bestemme', hand_over_sure: '{name} bestemmer så over regler og medlemmer i stedet for dig. Fortsæt?', joined_now: '{name} er nu med i gruppen!',
    devices: 'Mine enheder', this_device: 'denne', device_unknown: 'Ukendt enhed', device_added: 'Tilføjet {date}', device_used: 'Sidst brugt {date}', add_device: 'Tilføj en enhed', log_out: 'Log ud', log_out_sure: 'Log enheden ud? Alt fra gruppen slettes på den, næste gang den er på nettet.', log_out_others: 'Log alle andre ud',
    copy_code: 'Kopiér koden', share_code: 'Del koden', recovery: 'Gendannelseskode', recovery_hint: 'Med den kan du komme ind igen, hvis du mister alle dine enheder. Gem den i en adgangskodeboks, på papir eller i din mail. Den, der har den, kan logge ind som dig.', recovery_none: 'Du har kun denne enhed og ingen gendannelseskode. Mister du telefonen, skal {name} lave et nyt link til dig.', recovery_none_owner: 'Du bestemmer i gruppen, men har kun denne enhed og ingen gendannelseskode. Mister du telefonen, kan ingen længere rette regler eller invitere.', recovery_have: 'Du har en gendannelseskode. Laver du en ny, holder den gamle op med at virke.', recovery_make: 'Lav en gendannelseskode', recovery_new: 'Lav en ny', recovery_mail: 'Send med mail', recovery_subject: 'Gendannelseskode til Navnefinder', recovery_text: 'Min gendannelseskode til Navnefinder på {server}:\n\n{code}\n\nVælg “Jeg har en invitation” i appen, og indsæt koden. Del den ikke med nogen.', recovery_used: 'Du er inde igen. Har nogen fået fat i din telefon, så log de andre enheder ud her, og lav en ny gendannelseskode.', skip: 'Spring over',
    group_id: 'Gruppe-ID', what_is_this: 'Hvad er det?', group_id_hint: 'Serveren kan ikke læse, hvem der er med i jeres gruppe. Derfor har hver gruppe et tilfældigt ID. Oplys det, hvis du beder den, der driver serveren, om hjælp, så gruppen kan findes. Ingen kan komme ind i gruppen med det.',
    saving: 'Gem gruppen', saving_hint: 'Filen har alles svar og jeres regler. Den kan indlæses på startsiden som en ny gruppe, her eller på en anden server, hvis den, der bestemmer, er væk, eller I vil flytte. Forlad først gruppen her.', save_group: 'Gem gruppen i en fil', load_group: 'Indlæs en gemt gruppe', from_saved: 'Ny gruppe fra en gemt', from_saved_hint: 'Gemt {date}. Alle svar og regler følger med.', you_are: 'Hvem er du?', you_are_hint: 'Du kommer til at bestemme i den nye gruppe. De andre får et link hver, når gruppen er lavet.', comes_along: 'Kommer med', answers_n: 'Svar: {n}', e_same_names: 'To personer kan ikke have samme navn.', invite_again: 'Gruppen er klar. Tryk på Ret ud for hver af de andre, og send dem et nyt link.',
    notice_new_device: 'En ny enhed er logget ind som dig.', show: 'Vis', heir: 'Hvem skal bestemme, når du er væk?', cancel: 'Annullér',
    e_recovery_unsure: 'Forbindelsen røg, og din gamle kode virker måske ikke længere. Prøv igen, til du ser en ny.', e_other_session: 'Telefonen er gået over i en anden gruppe. Åbn appen igen.',
    e_bad_invitation: 'Linket eller koden virker ikke. Det kan være brugt, udskiftet eller for gammelt. Bed om et nyt.', e_insecure: 'Det kræver en sikker forbindelse (https) at bruge appen.', 
    privacy: 'Privatliv', privacy_link: 'Sådan behandler vi dine oplysninger', unused: 'Når ingen har åbnet gruppen i 12 måneder, slettes den fra serveren med alle svar. Dine egne svar bliver på din telefon.', message_ok: 'OK',
    start_code: 'Startkode', start_hint: 'Det kræver en kode at starte en gruppe her. Den kan bruges én gang. Er du inviteret, skal du ikke bruge nogen.',
    get_place: 'Få en gratis startkode', early: 'Tidlig adgang: Det er gratis nu, og der er ledige pladser. Senere kan det koste et lille engangsbeløb at starte en gruppe her. Noget kan stadig ændre sig eller fejle.', place_yours: 'Koden er din i 7 dage: {code}', places_full: 'Alle gratis pladser er taget lige nu.',
    next_n: 'Næste ({n} navne)', begin: 'Begynd at vælge navne', 
    e_need_start: 'Skriv en startkode for at starte en gruppe.', e_wrong_start: 'Startkoden virker ikke. Den kan være brugt eller for gammel.', e_no_places: 'Den sidste plads er lige blevet taget.', e_enough_codes: 'Du har fået flere koder i dag. Brug en af dem, eller prøv igen i morgen.', e_start_in_group: 'Du er allerede i en gruppe. Forlad den først, hvis du vil starte en ny.', e_owner_only: 'Det kan kun den, der bestemmer i gruppen.', 
    e_bad_backup: 'Filen er ikke en kopi fra Navnefinder.', e_update: 'Der er en ny version af appen. Luk den helt, og åbn den igen. Dine svar er gemt.', e_too_many_filters: 'Der er ikke plads til flere filtre.', e_answers_full: 'Gruppen har givet så mange svar, som serveren vil gemme. Nye svar er gemt på telefonen.', e_full: 'Serveren er fyldt. Dine svar er gemt på telefonen.', e_no_session: 'Serveren kender ikke længere denne telefon. Se under Indstillinger.',
    new_version: 'Der er en ny version af appen.', update_now: 'Opdatér',
    install: 'Læg appen på hjemmeskærmen', install_hint: 'Så åbner den som en almindelig app, også uden net.', install_now: 'Installér appen', install_ios: 'Åbn siden i Safari, tryk på Del, og vælg »Føj til hjemmeskærm«. Er du ikke logget ind, når du åbner den derfra, så lav et link her under “Tilføj en enhed”.', install_menu: 'Åbn browserens menu, og vælg »Installér app« eller »Føj til startskærm«.',
    server: 'Server', server_hint: 'Her ligger jeres gruppe, krypteret. Alle i gruppen skal bruge den samme server.', server_other: 'Brug en anden server', server_address: 'Serverens adresse', server_move: 'Du begynder forfra på den anden server, og gruppen her bliver, som den er. Vil du have dine svar med, så gem dem i en fil først, og indlæs den dér.', server_use: 'Brug serveren', server_leave: 'Vil du bruge en anden server, så forlad gruppen først. Gem den i en fil, hvis du vil have den med.', e_no_server: 'Der er ingen Navnefinder på den adresse, eller også er den for gammel til appen.', e_need_server: 'Vælg først, hvilken server I bruger.', e_other_server: 'Invitationen er til en anden server. Forlad gruppen her først.', invitation_server: 'Har du kun en kode, skal appen først være sat til den rigtige server.', server_go: 'Gå til serveren', e_bad_address: 'Det er ikke en gyldig adresse.',
    t_people: 'Kendte', people_hint: 'Kendte med fornavnet {name}. Dem, flest læser om på dansk Wikipedia, står først.', wikidata: 'Kilder: Wikipedia og Wikidata', dictionary: 'Slå op i Dansk Navneleksikon', dictionary_hint: 'Fra navneforskere på Københavns Universitet. Dækker cirka 3.000 fornavne. Tallene dér er alle i Danmark med navnet, ikke babyer pr. år.',
    living: 'Så mange hedder det nu', living_M: '{n} mænd', living_F: '{n} kvinder', living_few_M: '1-2 mænd', living_few_F: '1-2 kvinder', living_and: ' og ', living_none: 'Ingen i Danmark har {name} som fornavn.', living_hint: 'Alle, der boede i Danmark 1. januar {year}, i alle aldre. Kilde: Danmarks Statistik.', living_births: 'Babyer født her {first}-{latest}: mindst {n}.',
    f_theme: 'Myter og Bibelen', h_theme: 'Er flere valgt, er én af dem nok. Navnet skal være kendt fra en person eller gud derfra.', m_norse: 'Nordisk mytologi', m_classical: 'Græsk og romersk mytologi', m_bible: 'Bibelen', m_celtic: 'Keltiske sagn', m_hindu: 'Hinduisme og buddhisme',
    e_unknown_member: 'Personen er ikke længere i gruppen.',
    e_nickname_taken: 'Der er allerede en med det navn i gruppen.',
    e_group_full: 'Gruppen er fuld.', e_bad_nickname: 'Skriv dit navn (højst 30 tegn).', e_slow_down: 'For mange forsøg. Vent lidt, og prøv igen.',
    e_offline: 'Ingen forbindelse. Prøv igen.', e_other: 'Noget gik galt. Prøv igen.', retry: 'Prøv igen',
  },
  en: {
    app: 'Name finder', tagline: 'Find a baby name together. Swipe through the approved Danish first names and see which ones you both like.', how: 'You each answer yes, maybe or no. When everyone says yes, you agree. A single no removes the name for everyone.',
    nickname: 'Your name', gender: 'What are you looking for?', boy: 'Boy', girl: 'Girl', both: 'Both',
    start: 'Start a group', 
    back: 'Back', join: 'Join',
    swipe: 'Names', search: 'Search', lists: 'Progress', filters: 'Rules', settings: 'Settings',
    no: 'No', maybe: 'Maybe', yes: 'Yes', undo: 'Undo', left: 'Names left: {n}',
    unisex: 'Unisex', latest: '{n} babies in {year}', latest_low: 'under 3 babies in {year}', total: '{n} since {year}', never: 'under 3 babies a year since {year}', match: 'You agree on {name}!', agree: 'You agree!', agree_on: 'Go on', agree_all: 'See all you agree on',
    look: 'Look', look_tape: 'Name tape', look_clean: 'Clean', look_soft: 'Soft', light: 'Light or dark', light_auto: 'Automatic', light_light: 'Light', light_dark: 'Dark', look_hint: 'Applies only on this device.',
    surname: 'Surname on the cards', surname_hint: 'See how the names go with your surname. It isn’t sent anywhere.', buzz: 'Vibrate when I answer', loading: 'Loading names …',
    empty: 'No more names', empty_text: 'Loosen the filters to see more names, or see under Progress what you have so far.', empty_other: 'You have answered all the names the filters show. {name} can loosen the filters if you want to see more. Under Progress you can see what you have so far.',
    edit_filters: 'Edit rules', invite_hint: 'You are alone in the group. Invite your partner to find names you share.',
    matches: 'Everyone says yes', matches_none: 'When everyone in the group says yes to a name, it appears here.',
    possible: 'Yes or maybe from everyone', my_yes: 'My yes', my_maybe: 'My maybe', wait_yes: 'My yes, waiting for the others', wait_maybe: 'My maybe, waiting for the others', out: 'Ruled out', out_hint: 'A single no is enough to rule a name out for everyone.',
    none: 'None yet.', waiting: 'Names others like that you have not answered yet: {n}. You see their answers once you have given yours.', me: 'You', withdrawn: 'withdrew the answer', close: 'Close', change: 'Change answer for {name}', no_answer: 'No answer',
    show_all: 'Show all {n}',
    order: 'Order', random: 'Random', popular: 'Popular', smart: 'Smart', alphabet: 'Alphabetical', order_alphabet: 'From A to Å. Names the others like come when it is their turn.', alphabet_gaps: 'There will be gaps in the alphabet: the names you don’t see went to the others, and you get them if they like them. So you don’t do the same work twice, even if several of you choose alphabetical.',
    search_hint: 'Search for a name', only_open: 'Only names without an answer', show_all_names: 'Show all names', show_all_hint: 'Also those the group’s filters hide.', found: 'Names: {n}', nothing_found: 'No names fit the search.', not_approved: '“{name}” is not on the list of approved first names. Familieretshuset has to approve it before you can use it.', approved_girl: '“{name}” is only approved as a girl’s name, and you are looking for boys’ names.', approved_boy: '“{name}” is only approved as a boy’s name, and you are looking for girls’ names.', hidden_name: '“{name}” exists, but is hidden by your choices above.', jump: 'Go to letter', more: 'Show more',
    order_random: 'The names come in random order.', order_popular: 'The names come in random order, but the more babies were given a name in the chosen period, the likelier it is to come soon. Rare names turn up now and then too.',
    order_smart: 'Mostly names like the ones you said yes and maybe to: sound, length, popularity and origin. It improves the more you answer. Some random names are always included.',
    reveal: 'When can you see each other’s answers?', reveal_after: 'After answering yourself', reveal_after_hint: 'So you don’t influence each other.',
    reveal_always: 'Always', reveal_always_hint: 'Also while you are choosing.', reveal_never: 'Never', reveal_never_hint: 'Only the names you agree on.',
    reveal_all: 'Applies to everyone in the group, and only you can change it.', reveal_other: 'Applies to everyone in the group, and {name} decides on it.', saved: 'Saved', others: 'The others like',
    info: 'About {name}', t_origin: 'Origin', t_popularity: 'Popularity', t_answers: 'Answers',
    origin_unknown: 'Unknown origin', unsourced: 'The origin was suggested by AI and has no source yet.', no_origin: 'We have no information about where this name comes from.', form_of: 'A form of {name}', about_base: 'About {name}', source_at: 'Source: {site}', only_english: '', retold: 'Retold briefly in English by AI.',
    no_births: 'Fewer than 3 babies a year were given this name since {year}.', boys: 'Boys', girls: 'Girls', under3: 'under 3',
    table: 'Show as table', year: 'Year', drag_hint: 'Drag along the graph to see each year.',
    o_nordic: 'Nordic', o_germanic: 'Germanic and English', o_hebrew: 'Hebrew', o_greek: 'Greek', o_latin: 'Latin', o_romance: 'French, Italian, Spanish', o_celtic: 'Celtic', o_slavic: 'Slavic', o_baltic: 'Finnish, Baltic, Hungarian', o_albanian: 'Albanian', o_greenlandic: 'Greenlandic', o_arabic: 'Arabic', o_persian: 'Persian and Kurdish', o_turkic: 'Turkish', o_indian: 'Indian', o_eastasian: 'East Asian', o_african: 'African', births_hint: 'Statistics Denmark only publishes numbers of 3 or more a year. Lower ones count as 0.', show_n: 'Show names ({n})', show_none: 'No names fit',
    p_year: 'In {year}', p_ten: 'Last 10 years', p_all: 'Since {year}',
    filter_title: 'Filters', add_filter: 'Add condition', 
    add_group: 'Empty parentheses', 
    join_all: 'all (and)', join_any: 'at least one (or)', join_one: 'exactly one', c_all: 'and', c_any: 'or', only_one: 'exactly one of', paren: 'Parentheses',
    by_typing: 'Type it yourself instead', by_tapping: 'Tap instead of typing', typed: 'Expression', typed_example: '(Only short names AND Only Nordic names) OR Hide rare names', typed_hint: 'AND goes before OR where there are no parentheses. Exactly one of needs parentheses: exactly one of (this OR that). Enter takes the first suggestion.', x_midway: 'Choose below, or keep typing.', x_unknown: 'There is no filter called “{what}”.', x_loop: '“{what}” can’t be used here, as the filter would end up in itself.', x_missing: 'A filter is missing after “{what}”.', x_operator: 'AND or OR is missing before “{what}”.', x_unclosed: 'The parenthesis is never closed: “{what}”.', x_unopened: 'There is one ) too many: “{what}”.', x_one: 'There must be a parenthesis after exactly one of: “{what}”.', x_big: 'The expression is too long.', tap_hint_simple: 'Tap a condition or an AND/OR to change it.', composite: 'Composite filters', composite_new: 'New composite filter', composite_none: 'A composite filter puts other filters together with and, or and parentheses, e.g. (short names AND Nordic names) OR my own.', composite_first: 'Which filter should be the first?', add_use: 'Add filter', in_use: 'The filter is used in “{name}”. Remove it there first.', tap_hint: 'Tap a filter, an AND/OR or a parenthesis to change it.', add_inside: 'Add inside the parentheses', how_join: 'How many must fit?', join_scope: 'Applies to everything at the same level. If only these two belong together, put them in parentheses:', pair: 'Put these two in parentheses', pair_with: 'Put in parentheses with …', remove_group: 'Remove parentheses and contents', unwrap: 'Remove parentheses only', move: 'Move to …', outside: 'Outermost', too_many: 'There is no room for more conditions.',
    own: 'Simple filters',
    progress: 'How far are you?', pool_all: 'All names', pool_mine: 'With filters', p_agreed: 'Agreed on', p_ruled_out: 'Ruled out', p_partly: 'Waiting for someone', p_untouched: 'Not seen yet', settled: '{percent} settled: {done} of {total} names', left_chart: 'Names left', forecast: 'Expected', on_day: '{day}: {n} left',
    eta: 'You settle about {rate} names a day. At that speed you are through in {time}, around {date}.', eta_few: 'Once you have settled 20 names, we can estimate when you will be done.', eta_idle: 'You have not settled any names in the past week, so we can’t estimate when you will be done.', eta_done: 'You are through all the names!', eta_far: 'At that speed it takes over 5 years. Filters make the list shorter.',
    swiping: 'You have {n} names left, about {time} of swiping at your group’s {pace} seconds per name.', u_minute: ['minute', 'minutes'], u_hour: ['hour', 'hours'], u_day: ['day', 'days'], u_week: ['week', 'weeks'], u_month: ['month', 'months'], u_year: ['year', 'years'],
    must: 'Must', must_not: 'Must not', not: 'NOT', remove: 'Remove', alone: '{n} names on its own', not_filled: 'Not filled in', done: 'Done',
    f_births: 'Number of babies', f_length: 'Length', f_starts: 'Starts with', f_ends: 'Ends with', f_contains: 'Contains', f_origin: 'Origin', f_unisex: 'Unisex name', f_accents: 'Accents and special letters', f_double: 'Double name',
    h_unisex: 'Approved for both boys and girls.', h_accents: 'Letters other than a to å, such as é or ü.', h_double: 'With a hyphen or space, such as Anne-Marie.', h_text: 'Separate several options with commas. One of them is then enough, e.g. a, el.', h_origin: 'If you choose several, one of them is enough. Many rare names have no known origin.',
    span_1: 'In {year}', span_n: 'Last {n} years', span_all: 'Since {year}', period: 'Period', counted: 'Count babies', c_total: 'In total', c_every: 'Every year', c_some: 'At least one year',
    ch_total: 'All the years added up.', ch_every: 'The number must fit in every single one of the years.', ch_some: 'The number must fit in at least one of the years.',
    least: 'At least', most: 'At most', scale: 'What is high and low?', scale_intro: 'The most popular name, number 10 and so on, {period}:', scale_every: 'The number is the name’s lowest year.', scale_some: 'The number is the name’s highest year.', scale_used: 'Only {n} names have a number above 0.', nr: 'No. {rank}',
    letters: 'From {min} to {max} letters', letters_same: 'Exactly {min} letters', from: 'From', to: 'To',
    s_between: '{min} to {max} babies', s_least: 'at least {min} babies', s_most: 'at most {max} babies', s_total: 'in total', s_every: 'every year', s_some: 'in at least one year', or: 'or',
    invite: 'Invite', share: 'Share link', copied: 'Copied', 
    share_text: 'Want to find a name with me?', members: 'In the group', voted: 'Answered: {n}', you: 'you',
    looking_for: 'We are looking for', looking_hint: 'Applies to everyone in the group, and anyone can change it.', language: 'Language', leave: 'Leave the group',
    leave_sure: 'Your answers will be deleted on the server, and everything from the group on the phone. Save the group to a file first to keep them, or to go on in a new group.', leave_owner: 'Your answers will be deleted on the server, and everything from the group on the phone. {name} will then be in charge. Save the group to a file first to keep your answers, or to go on in a new group.', leave_last: 'You are the last one, so the whole group and all answers will be deleted on the server and the phone. Save the group to a file first to keep them.',
    source: 'The names come from Familieretshuset’s list of approved first names. This is our own version, not the official list.',
    source_link: 'See the official list', source_date: 'Our list was last updated {date}.', source_top: 'Popularity: Statistics Denmark, names of newborns. Origin: Wikipedia and Wiktionary, shortened', code_link: 'Source code (free software, AGPL)',
    own_new: 'New simple filter', own_edit: 'Edit the filter', edit_own: 'Edit {name}', own_none: 'A simple filter is your own conditions, e.g. at most 4 letters and ends with a.', own_name: 'Name of the filter (optional)', own_first: 'What must the names fit?',
    all_boy: 'There are {total} approved names for boys in all. {left} are unanswered, and the filters show {n} of them.', all_girl: 'There are {total} approved names for girls in all. {left} are unanswered, and the filters show {n} of them.', all_both: 'There are {total} approved names in all. {left} are unanswered, and the filters show {n} of them.',
    own_save: 'Save the filter', delete_own: 'Delete the filter', delete_sure: 'Delete the filter?', gives: 'The filter leaves {n} names on its own.', hides: 'hides {n}', 
    std_rare: 'Hide rare names', std_rare_hint: 'At most 3 babies in total since {first}', std_current: 'Only names in use now', std_current_hint: 'At least 3 babies in {latest}', std_common: 'Hide the most popular', std_common_hint: 'Over 100 babies in {latest}',
    std_short: 'Only short names', std_short_hint: 'At most 5 letters', std_nordic: 'Only Nordic names', std_nordic_hint: 'Names with a known Nordic origin', std_double: 'Hide double names', std_double_hint: 'E.g. Anne-Marie',
    std_accents: 'Hide special letters', std_accents_hint: 'E.g. é, ü and ç', std_unisex: 'Hide unisex names', std_unisex_hint: 'Approved for both boys and girls',
    g_babies: 'Number of babies', g_rank: 'Rank', g_babies_chart: 'Babies named {name}, {first}-{latest}', g_rank_chart: 'Rank of the name {name}, {first}-{latest}', g_babies_hint: 'Statistics Denmark only publishes numbers of 3 or more a year.', g_rank_hint: 'No. 1 is the most used name of the year. Boys and girls are counted separately. Years with under 3 babies are at the bottom with dots, as the rank isn’t known.',
    filters_alone: 'The filters decide which names come up. They also apply to those you invite, and only you can change them. You can do that at any time without losing answers.', filters_boss: 'The filters apply to everyone in the group, and only you can change them. You can do that at any time without anyone losing answers.', filters_other: '{name} decides on the filters, and they apply to everyone in the group. The order further down is your own choice.', filters_start: 'Choose which names you want to see, or just go on. “Only names in use now” is on, because most approved names are very rare. The filters also apply to those you invite. You can always change them here under Rules without losing answers.',
    split: 'The order only applies to you. Each of you first gets your own part of the names, so you don’t spend time on the same ones. Along the way you also get the names the others like, so that you can agree.', held: ' · {n} answers waiting for a connection',
    gone: 'No longer approved', gone_hint: 'The name was taken off the list of approved names. Your answers are kept and count again if it returns.', text_waits: 'The text is fetched when there is a connection.', news: 'The list of names was updated. New names: {added}. Removed: {removed}. Your answers are kept.',
    sync: 'Synchronisation', last_sync: 'Last synchronised', never_sync: 'never', since_sync: 'Answers not sent yet', other_unsent: 'Filters or choices are waiting to be sent too.',
    advanced: 'Advanced settings', often: 'Synchronise automatically', every_1: 'After 10 names or 1 minute', every_5: 'Every 5 minutes', every_15: 'Every 15 minutes', every_60: 'Every hour', every_1440: 'Once a day', every_null: 'Only when I tap', only_wifi: 'Only on Wi-Fi', often_hint: 'It also happens when you leave the app with answers that aren’t sent. The others’ answers are fetched at the same time.', sync_hint: 'Every answer is saved on the phone first, so none are lost without a connection.', sync_now: 'Synchronise now', syncing: 'Synchronising …', no_contact: 'There is no connection right now.', not_saved: 'The browser can’t save on this phone, so keep the app open until everything is sent.',
    lost: 'The server no longer knows this phone. All your answers are still here. Use a new invitation or your recovery code, or start a new group, and they come along.', lost_new: 'Start a new group with my answers',
    lost_removed: 'You are no longer in the group. Your own answers are still here, and you can start a new group with them.',
    have_invitation: 'I have an invitation', invitation: 'Link or code', invitation_hint: 'Paste the link you got, or enter your recovery code.', invitation_scan: 'If you have a QR code, scan it with the phone’s camera. It opens here in the app.', go_on: 'Continue', join_as: '{by} invites you to find a name together. You are {name}.', join_plain: 'You are invited to find a name together. You are {name}.', join_device: 'Log in on this device as {name}.', join_recovery: 'Welcome back, {name}.', join_here: 'This phone is already logged in to the group as {name}.', join_leaves: 'This phone is already in a group. It leaves that one if you continue.', wrong_person: 'Not {name}? Then don’t use the link, but ask for your own.',
    install_first: 'On an iPhone, put the app on the home screen first', install_first_hint: 'Otherwise you have to log in again there. Copy the invitation, put the app on the home screen, open it and choose “I have an invitation”.', copy_invitation: 'Copy the invitation', join_anyway: 'Continue here in Safari',
    invite_person: 'Invite a person', invite_name: 'The person’s name', invite_may: 'May invite others', invite_may_hint: 'Can only add new people, not change or remove anyone.', make_link: 'Make a link', link_for: 'Link for {name}', link_hint: 'Only send it to {name}. It works once, until {date}, and whoever uses it is {name} in the group.', link_device: 'Open the link or scan the code on the other device within 15 minutes. It works once and gives access as you.', copy_link: 'Copy link', show_qr: 'QR code', link_lost: 'The link is only shown now. You can always make a new one.',
    invited_by: 'Invited by {name}',
    waiting_for: 'Invited, link valid until {date}', waiting_none: 'Not joined yet', owner_is: 'In charge of the group', may_invite: 'May invite', edit_person: 'Edit', new_link: 'New link', new_link_sure: 'Whoever uses the link becomes {name} in the group and can see all of {name}’s answers. Only make one if {name} has lost their phone or link. Continue?', rename: 'Save the name', remove_person: 'Remove from the group', remove_sure: 'Remove {name}? The name and all answers from {name} are deleted for everyone in the group. This can’t be undone.', hand_over: 'Put {name} in charge', hand_over_sure: '{name} then decides on rules and members instead of you. Continue?', joined_now: '{name} has joined the group!',
    devices: 'My devices', this_device: 'this one', device_unknown: 'Unknown device', device_added: 'Added {date}', device_used: 'Last used {date}', add_device: 'Add a device', log_out: 'Log out', log_out_sure: 'Log the device out? Everything from the group is deleted on it the next time it is online.', log_out_others: 'Log out all others',
    copy_code: 'Copy the code', share_code: 'Share the code', recovery: 'Recovery code', recovery_hint: 'It gets you back in if you lose all your devices. Keep it in a password manager, on paper or in your mail. Whoever has it can log in as you.', recovery_none: 'You only have this device and no recovery code. If you lose the phone, {name} has to make a new link for you.', recovery_none_owner: 'You are in charge of the group, but only have this device and no recovery code. If you lose the phone, nobody can change rules or invite any more.', recovery_have: 'You have a recovery code. If you make a new one, the old one stops working.', recovery_make: 'Make a recovery code', recovery_new: 'Make a new one', recovery_mail: 'Send by mail', recovery_subject: 'Recovery code for Name finder', recovery_text: 'My recovery code for Name finder at {server}:\n\n{code}\n\nChoose “I have an invitation” in the app and paste the code. Don’t share it with anyone.', recovery_used: 'You are back in. If somebody has got hold of your phone, log the other devices out here, and make a new recovery code.', skip: 'Skip',
    group_id: 'Group ID', what_is_this: 'What is this?', group_id_hint: 'The server can’t read who is in your group. So each group has a random ID. If you ask whoever runs the server for help, give them the ID, so they can find the group. Nobody can get into the group with it.',
    saving: 'Save the group', saving_hint: 'The file has everybody’s answers and your rules. It can be loaded on the start page as a new group, here or on another server, if whoever is in charge is gone or you want to move. Leave the group here first.', save_group: 'Save the group to a file', load_group: 'Load a saved group', from_saved: 'New group from a saved one', from_saved_hint: 'Saved {date}. All answers and rules come along.', you_are: 'Who are you?', you_are_hint: 'You will be in charge of the new group. The others get a link each when the group is made.', comes_along: 'Comes along', answers_n: 'Answers: {n}', e_same_names: 'Two people can’t have the same name.', invite_again: 'The group is ready. Tap Edit next to each of the others, and send them a new link.',
    notice_new_device: 'A new device has logged in as you.', show: 'Show', heir: 'Who should be in charge when you are gone?', cancel: 'Cancel',
    e_recovery_unsure: 'The connection broke, and your old code may no longer work. Try again until you see a new one.', e_other_session: 'The phone has gone to another group. Open the app again.',
    e_bad_invitation: 'The link or code doesn’t work. It may have been used, replaced or too old. Ask for a new one.', e_insecure: 'The app needs a secure connection (https).', 
    privacy: 'Privacy', privacy_link: 'How we handle your data', unused: 'When nobody has opened the group for 12 months, it is deleted from the server with all answers. Your own answers stay on your phone.', message_ok: 'OK',
    start_code: 'Start code', start_hint: 'Starting a group here takes a code. It works once. If you are invited you don’t need one.',
    get_place: 'Get a free start code', early: 'Early access: it is free now, and there are places left. Later, starting a group here may cost a small one-time fee. Things may still change or fail.', place_yours: 'The code is yours for 7 days: {code}', places_full: 'All free places are taken right now.',
    next_n: 'Next ({n} names)', begin: 'Start choosing names', 
    e_need_start: 'Enter a start code to start a group.', e_wrong_start: 'The start code doesn’t work. It may have been used or be too old.', e_no_places: 'The last place has just been taken.', e_enough_codes: 'You have been given several codes today. Use one of them, or try again tomorrow.', e_start_in_group: 'You are already in a group. Leave it first if you want to start a new one.', e_owner_only: 'Only the person in charge of the group can do that.', 
    e_bad_backup: 'The file is not a copy from Name finder.', e_update: 'There is a new version of the app. Close it completely and open it again. Your answers are kept.', e_too_many_filters: 'There is no room for more filters.', e_answers_full: 'The group has given as many answers as the server keeps. New ones are kept on the phone.', e_full: 'The server is full. Your answers are kept on the phone.', e_no_session: 'The server no longer knows this phone. See under Settings.',
    new_version: 'There is a new version of the app.', update_now: 'Update',
    install: 'Add the app to your home screen', install_hint: 'It then opens like any other app, also without a connection.', install_now: 'Install the app', install_ios: 'Open this page in Safari, tap Share and choose “Add to Home Screen”. If you are not logged in when you open it from there, make a link here under “Add a device”.', install_menu: 'Open the browser’s menu and choose “Install app” or “Add to Home screen”.',
    server: 'Server', server_hint: 'Your group is kept here, encrypted. Everyone in the group must use the same server.', server_other: 'Use another server', server_address: 'The server’s address', server_move: 'You start over on the other server, and the group here stays as it is. To bring your answers, save them to a file first and load it there.', server_use: 'Use the server', server_leave: 'To use another server, leave the group first. Save it to a file if you want to bring it along.', e_no_server: 'There is no Name finder at that address, or it is too old for the app.', e_need_server: 'First choose which server you use.', e_other_server: 'The invitation is for another server. Leave the group here first.', invitation_server: 'If you only have a code, the app must be set to the right server first.', server_go: 'Go to the server', e_bad_address: 'That is not a valid address.',
    t_people: 'Famous', people_hint: 'Well-known people with the first name {name}. Those most read about on Danish Wikipedia come first.', wikidata: 'Sources: Wikipedia and Wikidata', dictionary: 'Look it up in Dansk Navneleksikon', dictionary_hint: 'By name researchers at the University of Copenhagen, in Danish. Covers about 3,000 first names. Its numbers are everyone in Denmark with the name, not babies per year.',
    living: 'How many have it now', living_M: '{n} men', living_F: '{n} women', living_few_M: '1-2 men', living_few_F: '1-2 women', living_and: ' and ', living_none: 'Nobody in Denmark has {name} as a first name.', living_hint: 'Everyone living in Denmark on 1 January {year}, of all ages. Source: Statistics Denmark.', living_births: 'Babies born here {first}-{latest}: at least {n}.',
    f_theme: 'Myths and the Bible', h_theme: 'If you choose several, one of them is enough. The name must be known from a person or god in them.', m_norse: 'Norse mythology', m_classical: 'Greek and Roman mythology', m_bible: 'The Bible', m_celtic: 'Celtic legends', m_hindu: 'Hinduism and Buddhism',
    e_unknown_member: 'That person is no longer in the group.',
    e_nickname_taken: 'Somebody in the group already has that name.',
    e_group_full: 'The group is full.', e_bad_nickname: 'Enter your name (at most 30 characters).', e_slow_down: 'Too many attempts. Wait a little and try again.',
    e_offline: 'No connection. Try again.', e_other: 'Something went wrong. Try again.', retry: 'Try again',
  },
};
const BY_SA = 'https://creativecommons.org/licenses/by-sa/4.0/';
const OFFICIAL = 'https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/';

const kept = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* private window */ } },
};
let lang = kept.get('lang') || (/^(da|nb|nn|no|sv)/.test(navigator.language) ? 'da' : 'en');
const t = (key, vars = {}) => TEXT[lang][key].replace(/\{(\w+)\}/g, (_, k) => vars[k]);
const num = (n) => n.toLocaleString(lang === 'da' ? 'da-DK' : 'en-GB');

const main = document.getElementById('main');
const nav = document.getElementById('nav');
let me = null;
let tab = 'swipe';
let view = 0; // raised on every page change, so late answers don't draw over a newer page

// ---------- helpers ----------

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== 'list') el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

// Drawn on 24 x 24
const ICONS = {
  swipe: 'M5 8.5 16.5 5.4l2.9 10.7L7.9 19.2zM9.3 12l6-1.6M10.2 15l3.6-1',
  search: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.3 15.3 20 20',
  lists: 'M12 19.5S4.5 15 4.5 9.6A4 4 0 0 1 12 7.7a4 4 0 0 1 7.5 1.9C19.5 15 12 19.5 12 19.5z', filters: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.8v4.4M9 14.8v4.4',
  settings: 'M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4zM12 18.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM12 5.5V3M12 21v-2.5M5.5 12H3M21 12h-2.5M7.4 7.4 5.6 5.6M18.4 18.4l-1.8-1.8M7.4 16.6l-1.8 1.8M18.4 5.6l-1.8 1.8',
  no: 'M6 6l12 12M18 6 6 18', yes: 'M12 19.5S4.5 15 4.5 9.6A4 4 0 0 1 12 7.7a4 4 0 0 1 7.5 1.9C19.5 15 12 19.5 12 19.5z', maybe: 'M8.5 9a3.5 3.5 0 1 1 5.2 3c-1.2.7-1.7 1.3-1.7 2.7M12 18.4v.1',
  undo: 'M8.5 5 4.5 9l4 4M5 9h9a5 5 0 0 1 0 10h-3',
};
const icon = (name) => svg('svg', { viewBox: '0 0 24 24', class: `icon i-${name}`, 'aria-hidden': 'true' }, svg('path', { d: ICONS[name] }));

function show(...children) {
  main.className = '';
  main.replaceChildren(...children.flat(2).filter(Boolean));
  main.scrollTop = 0;
  requestAnimationFrame(globalThis.look.paint);
}

let toastTimer;
function toast(text, ms = 2600) {
  const el = document.getElementById('toast');
  el.textContent = text;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), ms);
}

const failed = (e) => { if (!TEXT[lang][`e_${e.message}`]) console.warn(e); toast(TEXT[lang][`e_${e.message}`] || t('e_other'), 4000); };

/** Runs a click's work once at a time and shows what went wrong. */
const run = (work) => async (event) => {
  event?.preventDefault();
  const button = event?.submitter || event?.currentTarget;
  if (button?.disabled) return;
  if (button) button.disabled = true;
  try { await work(event); } catch (e) { failed(e); } finally { if (button) button.disabled = false; }
};

function segmented(options, value, onpick) {
  const box = h('div', { className: 'seg' });
  for (const [key, label, disabled = false] of options) {
    box.append(h('button', {
      type: 'button', disabled, 'aria-pressed': String(key === value),
      onclick: () => {
        for (const b of box.children) b.setAttribute('aria-pressed', String(b.textContent === label));
        onpick(key);
      },
    }, label));
  }
  return box;
}
/** The three levels of openness, as radio buttons. */
function revealChoice(value, onpick) {
  return h('fieldset', {}, h('legend', {}, t('reveal')), ['after', 'always', 'never'].map((key) => h('label', { className: 'check' },
    h('input', { type: 'radio', name: 'reveal', value: key, checked: key === value, onchange: () => onpick(key) }),
    h('span', {}, t(`reveal_${key}`), h('span', { className: 'soft small' }, t(`reveal_${key}_hint`))))));
}
const infoButton = (name) => h('button', {
  type: 'button', className: 'info', ariaLabel: t('info', { name }), onpointerdown: (e) => e.stopPropagation(), onclick: run(() => infoDialog(name)),
}, 'i');
const genders = () => ['boy', 'girl', 'both'].map((g) => [g, t(g)]);
const languages = () => segmented([['da', 'Dansk'], ['en', 'English']], lang, (l) => {
  lang = l;
  kept.set('lang', l);
  document.documentElement.lang = l;
  const at = main.scrollTop;
  if (me) open(tab).then(() => { main.scrollTop = at; }); else welcome();
});

// ---------- welcome and joining ----------

const invitation = () => new URLSearchParams(location.hash.slice(1)).get('invite');
const onApple = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));
const installed = () => place.inApp || matchMedia('(display-mode: standalone)').matches || Boolean(navigator.standalone);
const privacyLink = () => place.server() && h('p', { className: 'small' }, h('a', { href: `${place.server()}/privacy#${lang}` }, t('privacy_link')));
const logo = () => h('div', { className: 'logo' }, t('app'));

let starting = false; // a new group is shown the rules, then the settings with the invitations, then the names
function entered(state, fresh = false) {
  starting = fresh;
  me = state;
  making = null;
  queue = [];
  past = [];
  remaining = null;
  history.replaceState(null, '', '/');
  open(fresh ? 'filters' : 'swipe');
}

function welcome() {
  view++;
  nav.hidden = true;
  document.documentElement.lang = lang; document.title = t('app');
  show(logo(), h('p', {}, t('tagline')), h('p', { className: 'soft' }, t('how')),
    h('button', { className: 'btn main', onclick: () => startGroup() }, t('start')),
    h('button', { className: 'btn', onclick: () => enterInvitation() }, t('have_invitation')),
    h('button', { type: 'button', className: 'btn', onclick: () => pickFile((saved) => fromSaved(saved)) }, t('load_group')),
    h('div', {}, h('p', { className: 'small soft' }, t('language')), languages()), privacyLink(), place.inApp && serverPart());
}

const startLink = () => new URLSearchParams(location.hash.slice(1)).get('start');
/** The code a server may want for a new group, or nothing where it doesn't. One can be had here while there are free places. */
function startCode(given = '') {
  const box = h('input', { type: 'text', autocomplete: 'off', autocapitalize: 'characters', spellcheck: false, maxLength: 200, value: given });
  const offer = h('div', {});
  const need = (wanted) => { el.hidden = !wanted; box.required = wanted; };
  const el = h('div', { hidden: !given }, h('label', {}, t('start_code'), box, h('span', { className: 'soft small' }, t('start_hint'))), offer);
  const ask = () => api('places').then(({ needed, free }) => {
    need(needed);
    if (box.value) return;
    offer.replaceChildren(h('p', { className: 'soft small' }, t(free ? 'early' : 'places_full')), free ? h('button', { type: 'button', className: 'btn', onclick: run(async () => {
      try {
        const { code } = await api('signup');
        box.value = code;
        offer.replaceChildren(h('p', { className: 'small', role: 'status' }, t('place_yours', { code })));
      } catch (e) { if (e.message === 'no_places') ask(); throw e; }
    }) }, t('get_place')) : '');
  }).catch(() => {}); // making the group tells what is wrong
  ask();
  return { el, value: () => (/#start=([\w-]+)/.exec(box.value)?.[1] ?? box.value).trim(),
    failed(e) { if (e.message === 'need_start') need(true); if (/_start$/.test(e.message)) box.focus(); } };
}

/** A link with a start code. In the app it also says which server. */
async function fromStartLink(typed) {
  if (me && !me.lost) throw new Error('start_in_group');
  const at = place.inApp ? place.serverOf(typed) : null;
  if (at && at !== place.server()) {
    if (!await place.answers(at)) throw new Error('no_server');
    place.setServer(at);
  }
  startGroup(/#start=([\w-]+)/.exec(typed)?.[1] ?? typed);
}

/** Only for the one who starts the group: these choices are the group's. */
function startGroup(given) {
  view++;
  nav.hidden = true;
  let gender = null;
  let reveal = 'after';
  const nickname = h('input', { type: 'text', maxLength: 30, required: true, autocomplete: 'given-name' });
  const start = h('button', { className: 'btn main', disabled: true }, t('start'));
  const code = startCode(given);
  show(
    logo(),
    h('form', { onsubmit: run(async () => {
      try { await entered(await api('create', { nickname: nickname.value, gender, reveal, start: code.value(), filters: me?.lost ? undefined : { standard: ['current'], own: [] } }), true); } catch (e) { code.failed(e); throw e; }
    }) },
      h('fieldset', {}, h('legend', {}, t('gender')),
        segmented(genders(), null, (g) => { gender = g; start.disabled = false; })),
      h('label', {}, t('nickname'), nickname), revealChoice(reveal, (v) => { reveal = v; }), code.el,
      h('p', { className: 'soft small' }, t('unused')), privacyLink(), start),
    backLink(),
  );
}

const backLink = (to) => h('button', { type: 'button', className: 'link', onclick: to ?? (() => { history.replaceState(null, '', '/'); if (me) open('settings'); else welcome(); }) }, t('back'));

function enterInvitation() {
  view++;
  nav.hidden = true;
  const box = h('input', { type: 'text', required: true, autocomplete: 'off', autocapitalize: 'none', spellcheck: false });
  show(logo(),
    h('form', { onsubmit: run(async () => (/#start=/.test(box.value) ? fromStartLink(box.value) : showInvitation(box.value))) },
      h('label', {}, t('invitation'), box, h('span', { className: 'soft small' }, t('invitation_hint')), place.inApp && place.server() && !place.ownServer() && h('span', { className: 'soft small' }, t('invitation_scan')), (place.ownServer() || !place.server()) && h('span', { className: 'soft small' }, ` ${t('invitation_server')}`)), h('button', { className: 'btn main' }, t('go_on'))), backLink());
  box.focus();
}

/** Tells who the link is for before it is used: it works only once. */
async function showInvitation(typed) {
  const before = place.server();
  const at = place.inApp ? place.serverOf(typed) : null; // a link says which server it is for
  if (at && at !== before) {
    if (me && !me.lost) throw new Error('other_server');
    if (!await place.answers(at)) throw new Error('no_server');
    place.setServer(at);
  }
  const found = await api('look', { secret: typed }).catch((e) => { if (place.inApp) place.setServer(before); throw e; });
  view++;
  nav.hidden = true;
  const { kind, by, nickname: name } = found;
  const same = me?.lost && me.id === found.member;
  const go = h('button', { type: 'button', className: 'btn main', onclick: run(async () => {
    entered(await api('accept', found));
    if (kind === 'recovery') { toast(t('recovery_used'), 6000); open('settings', 'devices'); }
  }) }, t('go_on'));
  const text = found.here ? t('join_here', { name }) : kind === 'device' ? t('join_device', { name }) : kind === 'recovery' ? t('join_recovery', { name }) : by && by !== name ? t('join_as', { by, name }) : t('join_plain', { name });
  const early = onApple() && !installed() && !found.here && [h('h2', {}, t('install_first')), h('p', {}, t('install_first_hint')), h('p', { className: 'small' }, t('install_ios').replace(/\. [^.]*\.$/, '.')),
    copyButton(t('copy_invitation'), `${place.server()}/#invite=${findSecret(typed)}`, true)];
  if (early) { go.className = 'btn'; go.textContent = t('join_anyway'); }
  show(logo(), h('p', {}, text), kind === 'join' && !found.here && h('p', { className: 'soft' }, t('how')), early,
    me && !found.here && !same && h('p', {}, t('join_leaves')), found.here ? null : go,
    kind === 'join' && !found.here && [h('p', { className: 'soft small' }, t('wrong_person', { name })), h('p', { className: 'soft small' }, t('unused')), privacyLink()], backLink());
}

const copyButton = (label, text, main = false) => h('button', { type: 'button', className: main ? 'btn main' : 'btn', onclick: run(async () => {
  if (await place.copy(text)) toast(t('copied')); else prompt(label, text);
}) }, label);

function pickFile(then) {
  const picker = h('input', { type: 'file', accept: '.json,application/json', hidden: true, onchange: run(async () => {
    const [chosen] = picker.files;
    picker.remove();
    if (chosen) await then(store.readBackup(await chosen.text()));
  }) });
  document.body.append(picker);
  picker.click();
}

/** A new group with the people, answers and rules of a saved one. Whoever does it is in charge. */
function fromSaved(saved) {
  view++;
  nav.hidden = true;
  let who = saved.members.find((m) => m.id === saved.me) ?? saved.members[0];
  const code = startCode();
  const rows = saved.members.map((m) => {
    const name = h('input', { type: 'text', maxLength: 30, required: true, value: m.nickname === '?' ? '' : m.nickname, ariaLabel: t('nickname') });
    const along = h('input', { type: 'checkbox', checked: true });
    const mine = h('input', { type: 'radio', name: 'who', checked: m === who, onchange: () => { who = m; draw(); } });
    return { m, name, along, mine };
  });
  const draw = () => rows.forEach(({ m, along }) => { along.disabled = m === who; if (m === who) along.checked = true; });
  draw();
  show(logo(), h('h1', {}, t('from_saved')), saved.made && h('p', { className: 'soft' }, t('from_saved_hint', { date: date(saved.made) })),
    h('form', { onsubmit: run(async () => {
      const chosen = rows.filter(({ m, along }) => m === who || along.checked).map(({ m, name }) => ({ ...m, nickname: name.value.trim() }));
      if (new Set(chosen.map((m) => m.nickname.toLowerCase())).size < chosen.length) throw new Error('same_names');
      const mine = chosen.find((m) => m.id === who.id);
      try {
        me = await api('create', { ...saved, ...mine, start: code.value(), people: chosen.filter((m) => m !== mine) });
      } catch (e) { code.failed(e); throw e; }
      entered(me);
      starting = true;
      if (chosen.length > 1) toast(t('invite_again'), 8000);
      open('settings', 'members');
    }) },
      h('fieldset', {}, h('legend', {}, t('you_are')), h('p', { className: 'soft small' }, t('you_are_hint')),
        rows.map(({ m, name, along, mine }) => h('div', { className: 'person' }, h('label', { className: 'check' }, mine, h('span', {}, `${m.nickname} · `, t('answers_n', { n: num(new Set(m.answers.map((a) => a.name)).size) }))), name,
          h('label', { className: 'check' }, along, h('span', {}, t('comes_along')))))),
      code.el, h('button', { className: 'btn main' }, t('start'))), backLink());
}

// ---------- swiping ----------

// ---------- swiping ----------

let queue = [];
const UNDO = 5;
let past = []; // the latest answers, for undo
let remaining = null;
let filling = null;
let generation = 0; // raised when the rules change, so older batches are thrown away
const pending = new Set(); // names whose answer is still on its way

function fill() {
  if (filling) return filling;
  const mine = generation;
  const skip = [...pending, ...queue.map((c) => c.name)]; // in the order they are shown
  filling = api('next', { skip }).then((data) => {
    if (mine !== generation || !me) return;
    me.members = data.members;
    remaining = Math.max(0, data.remaining - pending.size);
    const known = new Set([...queue.map((c) => c.name), ...pending, ...past.map((p) => p.card.name)]);
    queue.push(...data.cards.filter((c) => !known.has(c.name)));
  }).finally(() => { filling = null; });
  return filling;
}

async function swipePage() {
  const mine = ++view;
  if (!queue.length) {
    show(h('p', { className: 'soft' }, t('loading')));
    main.className = 'swipe';
    try { while (!queue.length && await fillChanged()); } catch (e) {
      if (mine !== view || !me) return;
      failed(e);
      show(h('p', {}, t('e_offline')), h('button', { className: 'btn main', onclick: swipePage }, t('retry')));
      return;
    }
    if (mine !== view) return;
  }
  drawCard();
}
/** Fetches once; true when the batch belonged to older rules and must be fetched again. */
async function fillChanged() {
  const mine = generation;
  const joined = filling !== null;
  await fill();
  return mine !== generation || (joined && !queue.length);
}

function factsOf(card) {
  const [first, latest] = me.years;
  return [card.gender === 'U' && t('unisex'), ...(card.total ? [
    card.latest ? t('latest', { n: num(card.latest), year: latest }) : t('latest_low', { year: latest }),
    t('total', { n: num(card.total), year: first }),
  ] : [t('never', { year: first })])].filter(Boolean).join(' · ');
}

/** The babies of all the years, as a small curve without numbers. */
function trend(births) {
  const series = births.length ? births : [0, 0];
  const top = Math.max(20, ...series); // a handful of babies shouldn't look like a wave
  const line = `M${series.map((v, i) => `${(i / (series.length - 1) * 260).toFixed(1)} ${(51 - v / top * 46).toFixed(1)}`).join('L')}`;
  return h('div', { className: 'since', ariaHidden: 'true' },
    svg('svg', { viewBox: '0 0 260 54', class: 'trend', preserveAspectRatio: 'none' }, svg('path', { class: 'area', d: `${line}L260 54L0 54z` }), svg('path', { class: 'line', d: line, 'vector-effect': 'non-scaling-stroke' })),
    h('div', { className: 'ends small' }, h('span', {}, me.years[0]), h('span', {}, me.years[1])));
}

function drawCard() {
  const card = queue[0];
  if (!card) {
    show(h('h1', {}, t('empty')), me.owner === me.id ? [h('p', {}, t('empty_text')), h('button', { className: 'btn main', onclick: () => open('filters') }, t('edit_filters'))]
      : [h('p', {}, t('empty_other', { name: me.members.find((m) => m.id === me.owner)?.nickname })), h('button', { className: 'btn main', onclick: () => open('lists') }, t('lists'))],
      past.length > 0 && h('button', { className: 'btn', onclick: run(undo) }, t('undo')));
    return;
  }
  const facts = factsOf(card);
  const verdict = h('div', { className: 'verdict', ariaHidden: 'true' });
  const surname = kept.get('surname');
  const el = h('div', { className: 'card' }, verdict,
    h('div', { className: 'name', lang: 'da' }, card.name), surname && h('div', { className: 'surname' }, surname),
    h('div', { className: 'from' }, card.origins.length ? card.origins.slice(0, 3).map((o) => h('span', {}, t(`o_${o}`))) : h('span', { className: 'none' }, card.of ? t('form_of', { name: card.of }) : t('origin_unknown'))),
    h('div', { className: 'fact small' }, facts),
    card.answers?.length ? h('div', { className: 'fact small' }, answersText(card.answers, me.members)) : null,
    infoButton(card.name), trend(card.series));
  const button = (vote) => h('button', { className: vote, onclick: () => answer(vote, el) },
    h('span', { className: 'glyph', ariaHidden: 'true' }, icon(vote)), t(vote));
  const waits = h('span', {}, waitingText());
  const mine = view;
  redraw = () => { if (mine === view) waits.replaceChildren(waitingText()); };
  show(
    h('div', { className: 'top' },
      h('span', { className: 'soft small' }, remaining === null ? '' : t('left', { n: num(remaining) }), waits),
      h('button', { className: 'link', onclick: run(undo), hidden: !past.length }, icon('undo'), t('undo'))),
    h('div', { className: 'stage' }, queue.length > 1 && h('div', { className: 'under' }), el),
    me.members.length === 1 && h('button', { className: 'link small', onclick: () => open('settings') }, t('invite_hint')),
    h('div', { className: 'votes' }, button('no'), button('maybe'), button('yes')),
  );
  main.className = 'swipe';
  fit(el);
  drag(el, verdict);
}

/** Reassurance while there is no connection: the answers are safe here. */
function waitingText() {
  const { waiting, error, lost } = store.getStatus();
  return waiting > 1 && (error || lost) ? h('button', { type: 'button', className: 'held', onclick: () => open('settings', 'sync') }, t('held', { n: num(waiting) })) : '';
}

/** Shrinks a long name until it fits on the card. */
function fit(el) {
  const lines = [...el.querySelectorAll('.name, .surname')];
  let size = 3.4;
  while (lines.some((x) => x.scrollWidth > x.clientWidth) && size > 1) el.style.setProperty('--size', `${size -= 0.2}rem`);
}

function drag(el, verdict) {
  let from = null;
  const read = (e) => {
    const x = e.clientX - from.x;
    const y = e.clientY - from.y;
    const vote = -y > 80 && -y > Math.abs(x) ? 'maybe' : x > 80 ? 'yes' : x < -80 ? 'no' : null;
    return { x, y, vote };
  };
  const release = () => {
    from = null;
    el.classList.add('back');
    el.style.transform = '';
    verdict.style.opacity = 0;
  };
  el.addEventListener('pointerdown', (e) => {
    if (from || !e.isPrimary || e.button) return;
    from = { x: e.clientX, y: e.clientY };
    el.classList.remove('back');
    el.setPointerCapture(e.pointerId);
  });
  el.addEventListener('pointermove', (e) => {
    if (!from || !e.isPrimary) return;
    const { x, y, vote } = read(e);
    el.style.transform = `translate(${x}px, ${Math.min(y, 20)}px) rotate(${x / 25}deg)`;
    verdict.textContent = vote ? t(vote) : '';
    verdict.style.opacity = vote ? 1 : 0;
  });
  el.addEventListener('pointerup', (e) => {
    if (!from || !e.isPrimary) return;
    const { vote } = read(e);
    if (vote) { from = null; answer(vote, el); } else release();
  });
  el.addEventListener('pointercancel', release);
}

function answer(vote, el) {
  const card = queue[0];
  if (!card || el.dataset.done) return;
  el.dataset.done = '1';
  queue.shift();
  if (remaining) remaining--;
  pending.add(card.name);
  buzz();
  const sent = api('vote', { name: card.name, vote }).then((data) => {
    if (data.match) agree(card.name);
  }).catch(failed).finally(() => pending.delete(card.name));
  past = [...past, { card, sent }].slice(-UNDO);
  if (queue.length < 5) fill().catch(() => { /* asked again when the queue is empty */ });
  el.style.transform = { no: 'translate(-120%, 20px) rotate(-14deg)', yes: 'translate(120%, 20px) rotate(14deg)', maybe: 'translate(0, -110%)' }[vote];
  el.classList.remove('back');
  el.classList.add('fly');
  const mine = view;
  setTimeout(() => { if (mine === view) swipePage(); }, 170);
}

const buzz = (strong = false) => { if (kept.get('buzz') !== 'off') place.buzz(strong); };

/** The moment this is all about: everybody has said yes, and this was the last one. */
function agree(name) {
  if (document.querySelector('dialog[open]')) { toast(t('match', { name }), 4000); return; }
  const hearts = Array.from({ length: 11 }, (_, i) => {
    const heart = icon('yes');
    const turn = i / 10 * 2 * Math.PI;
    heart.style.setProperty('--x', `${Math.cos(turn) * 110}px`);
    heart.style.setProperty('--y', `${Math.sin(turn) * 62}px`);
    return heart;
  });
  const dialog = h('dialog', { className: 'agree', ariaLabel: t('match', { name }), onclose: () => dialog.remove(), onclick: (e) => { if (e.target === dialog) dialog.close(); } },
    h('div', {}, h('div', { className: 'hearts' }, hearts), h('p', {}, t('agree')), h('p', { className: 'name', lang: 'da' }, [name, kept.get('surname')].filter(Boolean).join(' ')),
      h('button', { type: 'button', className: 'btn main', onclick: () => dialog.close() }, t('agree_on')),
      tab !== 'lists' && h('button', { type: 'button', className: 'btn', onclick: () => { dialog.close(); open('lists'); } }, t('agree_all'))));
  document.body.append(dialog);
  dialog.showModal();
  buzz(true);
}

async function undo() {
  const latest = past.at(-1);
  if (!latest) return;
  const { card, sent } = latest;
  await sent;
  await api('vote', { name: card.name, vote: null });
  past = past.filter((p) => p !== latest);
  queue = [card, ...queue.filter((c) => c.name !== card.name)];
  if (remaining !== null) remaining++;
  if (tab === 'swipe') { view++; drawCard(); }
}

document.addEventListener('keydown', (e) => {
  if (document.querySelector('dialog[open]')) return;
  const vote = { ArrowLeft: 'no', ArrowUp: 'maybe', ArrowRight: 'yes' }[e.key];
  const card = main.querySelector('.card');
  if (vote && card && tab === 'swipe') { e.preventDefault(); answer(vote, card); }
});

// ---------- search ----------

const looking = { text: '', open: false, all: false }; // kept while moving between pages

function searchPage() {
  const mine = ++view;
  const list = h('ul', { className: 'names found' });
  const status = h('div', { ariaLive: 'polite' });
  const letters = h('div', { className: 'letters', role: 'group', ariaLabel: t('jump') });
  const more = h('button', { type: 'button', className: 'btn', hidden: true, onclick: run(() => load(next)) }, t('more'));
  let asked = 0;
  let next = 0;
  let timer;

  const row = (card) => {
    const who = h('span', { className: 'soft small' });
    const buttons = ['no', 'maybe', 'yes'].map((vote) => h('button', {
      type: 'button', className: vote, ariaLabel: `${card.name}: ${t(vote)}`, onclick: run(async () => {
        const chosen = card.mine === vote ? null : vote; // the same button again withdraws the answer
        const { match } = await api('vote', { name: card.name, vote: chosen });
        queue = queue.filter((c) => c.name !== card.name);
        past = past.filter((p) => p.card.name !== card.name);
        if (match) agree(card.name);
        card.mine = chosen;
        // what the others said may show now
        const fresh = (await api('search', { text: card.name })).names.find((c) => c.name === card.name);
        if (fresh) card.answers = fresh.answers;
        draw();
      }),
    }, icon(vote)));
    const draw = () => {
      buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.className === card.mine)));
      const others = card.answers.filter((a) => a.id !== me.id);
      who.textContent = [card.latest ? t('latest', { n: num(card.latest), year: me.years[1] }) : card.total ? t('total', { n: num(card.total), year: me.years[0] }) : t('never', { year: me.years[0] }), others.length ? answersText(others, me.members) : ''].filter(Boolean).join(' · ');
    };
    draw();
    return h('li', {}, h('button', { type: 'button', className: 'n', onclick: run(() => infoDialog(card.name)) }, h('span', { lang: 'da' }, card.name), who),
      h('div', { className: 'answer' }, buttons));
  };

  async function load(start) {
    const number = ++asked;
    const text = looking.text.trim();
    const data = await api('search', { text, start, open: looking.open, filtered: !looking.all });
    if (number !== asked || mine !== view) return;
    if (start !== next || !start) list.replaceChildren();
    list.append(...data.names.map(row));
    next = start + data.names.length;
    more.hidden = next >= data.total;
    const name = text;
    const missing = text.length > 1 && data.exact === '' ? 'not_approved'
      : data.exact === 'F' && me.gender === 'boy' ? 'approved_girl'
        : data.exact === 'M' && me.gender === 'girl' ? 'approved_boy'
          : data.hidden ? 'hidden_name' : null;
    status.replaceChildren(h('p', { className: 'soft small' }, data.total ? t('found', { n: num(data.total) }) : t('nothing_found')),
      missing ? h('p', {}, t(missing, { name })) : '');
    if (data.letters) {
      letters.replaceChildren(...Object.entries(data.letters).map(([letter, at]) => h('button', {
        type: 'button', onclick: run(async () => { next = -1; await load(at); list.scrollIntoView(); }),
      }, letter)));
    }
    letters.hidden = !data.letters;
  }
  const search = (wait = 200) => {
    clearTimeout(timer);
    timer = setTimeout(() => { next = -1; load(0).catch(failed); }, wait);
  };
  const check = (key, label, hint) => h('label', { className: 'check' }, h('input', {
    type: 'checkbox', className: 'switch', role: 'switch', checked: looking[key], onchange: (e) => { looking[key] = e.target.checked; search(0); },
  }), h('span', {}, t(label), hint && h('span', { className: 'soft small' }, t(hint))));
  show(h('div', { className: 'search' }, h('input', {
    type: 'search', value: looking.text, placeholder: t('search_hint'), ariaLabel: t('search_hint'), autocomplete: 'off', autocapitalize: 'words', spellcheck: false, maxLength: 40,
    oninput: (e) => { looking.text = e.target.value; search(); },
  })), check('open', 'only_open'), filtering() && check('all', 'show_all_names', 'show_all_hint'), letters, status, list, more);
  // the next page loads by itself when the end comes into view
  const ahead = new IntersectionObserver((seen) => {
    if (mine !== view) ahead.disconnect();
    else if (seen.some((e) => e.isIntersecting) && !more.hidden && !more.disabled) more.click();
  }, { root: main, rootMargin: '400px' });
  ahead.observe(more);
  return load(0);
}

// ---------- lists ----------

async function listsPage() {
  const mine = ++view;
  const [data, progress] = await Promise.all([api('lists'), api('progress', { zone: -new Date().getTimezoneOffset() })]);
  if (mine !== view) return;
  me.members = data.members;
  const row = (card) => {
    const mineNow = card.answers.find((a) => a.id === me.id)?.vote || '';
    return h('li', {},
      h('button', { className: 'n', onclick: run(() => infoDialog(card.name, 'answers')) },
        h('span', { lang: 'da' }, card.name), h('span', { className: 'soft small' }, answersText(card.answers, data.members))),
      infoButton(card.name),
      h('select', {
        ariaLabel: t('change', { name: card.name }),
        onchange: async (e) => {
          try {
            await api('vote', { name: card.name, vote: e.target.value || null });
            queue = queue.filter((c) => c.name !== card.name);
            past = past.filter((p) => p.card.name !== card.name);
          } catch (err) { failed(err); }
          const at = main.scrollTop;
          await listsPage().catch(failed);
          main.scrollTop = at;
        },
      }, ['yes', 'maybe', 'no', ''].map((v) => h('option', { value: v, selected: v === mineNow }, v ? t(v) : t('no_answer')))));
  };
  const section = (key, cards, none, className = '') => {
    const list = h('ul', { className: `names ${className}` }, cards.slice(0, 30).map(row));
    const more = cards.length > 30 && h('button', {
      className: 'link', onclick: () => { list.append(...cards.slice(30).map(row)); more.remove(); },
    }, t('show_all', { n: num(cards.length) }));
    return [h('h2', {}, `${t(key)} `, h('span', { className: 'count' }, num(cards.length))),
      cards.length ? list : h('p', { className: 'soft' }, none), more];
  };
  const alone = data.members.length === 1;
  show(section('matches', data.matches, t('matches_none'), 'match'),
    data.others.length ? section('others', data.others, '') : data.waiting && me.reveal === 'after' ? h('p', { className: 'soft small' }, t('waiting', { n: num(data.waiting) })) : null,
    data.possible.length ? section('possible', data.possible, '') : null, progressPart(progress),
    section(alone || me.reveal === 'never' ? 'my_yes' : 'wait_yes', data.yes, t('none')),
    section(alone || me.reveal === 'never' ? 'my_maybe' : 'wait_maybe', data.maybe, t('none')),
    section('out', data.no, t('none')), alone ? null : h('p', { className: 'soft small' }, t('out_hint')), data.gone.length ? [section('gone', data.gone, ''), h('p', { className: 'soft small' }, t('gone_hint'))] : null);
}

const locale = () => (lang === 'da' ? 'da-DK' : 'en-GB');
const day = (at) => new Date(at).toLocaleDateString(locale(), { day: 'numeric', month: 'short' });
const date = (iso) => new Date(iso).toLocaleDateString(locale(), { dateStyle: 'long', timeZone: 'UTC' });
const moment = (at) => new Date(at).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' });

function answersText(answers, members) {
  const who = new Map(members.map((m) => [m.id, m.id === me.id ? t('me') : m.nickname]));
  return answers.map((a) => `${who.get(a.id) || '?'}: ${t(a.vote).toLowerCase()} ${day(a.at)}`).join(' · ');
}

// ---------- about a name ----------

async function infoDialog(name, tabName = 'origin') {
  const [info, { history: answers }] = await Promise.all([api('info', { name }), api('history', { name })]);
  const tabs = { origin: originTab, popularity: popularityTab, ...(info.people?.length ? { people: peopleTab } : {}), ...(answers.length ? { answers: answersTab } : {}) };
  const body = h('div', { role: 'tabpanel', className: 'panel' });
  const bar = h('div', { className: 'tabs', role: 'tablist' });
  const pick = (key) => {
    for (const b of bar.children) b.setAttribute('aria-selected', String(b.dataset.tab === key));
    body.replaceChildren(...tabs[key](info, answers).flat().filter(Boolean));
  };
  for (const key of Object.keys(tabs)) {
    const button = h('button', { type: 'button', role: 'tab', onclick: () => pick(key) }, t(`t_${key}`));
    button.dataset.tab = key;
    bar.append(button);
  }
  const dialog = h('dialog', { ariaLabel: t('info', { name }), onclose: () => dialog.remove(), onclick: (e) => { if (e.target === dialog) dialog.close(); } },
    h('div', { className: 'about' }, h('h2', { lang: 'da' }, name), bar, body,
      h('button', { type: 'button', className: 'btn', onclick: () => dialog.close() }, t('close'))));
  document.body.append(dialog);
  pick(tabs[tabName] ? tabName : 'origin');
  dialog.showModal();
}

function originTab(info) {
  const tags = info.origins.length ? h('p', { className: 'tags' }, info.origins.map((o) => h('span', {}, t(`o_${o}`)))) : null;
  const base = info.of ? h('p', {}, t('form_of', { name: info.of }), '. ', h('button', {
    type: 'button', className: 'link inline', onclick: run(async (e) => {
      const old = e.currentTarget.closest('dialog');
      await infoDialog(info.of);
      old.close();
    }),
  }, t('about_base', { name: info.of }))) : null;
  if (base && !info.of_known) base.lastChild.remove();
  const told = (all) => { // in this language, else in the other
    const key = all[lang] ? lang : ['da', 'en'].find((x) => all[x]);
    const [text, url, ours] = all[key] || [];
    return text && [h('p', { lang: key }, text), h('p', { className: 'soft small' },
      h('a', { href: url, rel: 'noopener', target: '_blank' }, t('source_at', { site: new URL(url).hostname })), ' (', h('a', { href: BY_SA, rel: 'noopener', target: '_blank' }, 'CC BY-SA 4.0'), '). ',
      ours ? t('retold') : key === 'en' && lang === 'da' ? t('only_english') : '')];
  };
  const about = told(info.text);
  const figures = (info.figures || []).map((f) => [h('h3', {}, t(`m_${f.theme}`)), told(f)]).flat(2);
  const common = Object.values(info.births).flat().reduce((a, b) => a + (b || 0), 0) >= 100; // the dictionary has most of these, and few others
  return [tags, base, info.unsourced && h('p', { className: 'soft small' }, t('unsourced')), about, figures,
    !about && !figures.length && (info.waiting ? h('p', { className: 'soft' }, t('text_waits')) : !tags && !base && h('p', { className: 'soft' }, t(info.gone ? 'gone_hint' : 'no_origin'))),
    common && h('p', { className: 'small' }, h('a', { href: `https://ordnet.dk/dnl/ordbog/${encodeURIComponent(info.name.toLowerCase())}`, rel: 'noopener', target: '_blank' }, t('dictionary')), h('br'), h('span', { className: 'soft' }, t('dictionary_hint')))].flat();
}

function peopleTab(info) {
  return [h('p', { className: 'soft small' }, t('people_hint', { name: info.name })),
    h('ul', { className: 'names people' }, info.people.map(([who, da, en, url]) => h('li', {}, h('p', {},
      h('a', { href: url, rel: 'noopener', target: '_blank' }, who), h('br'), h('span', { className: 'soft small' }, (lang === 'da' ? da || en : en || da)))))),
    h('p', { className: 'soft small' }, t('wikidata'))];
}

function answersTab(info, answers) {
  return [h('ul', { className: 'names' }, answers.map((e) => h('li', {},
    h('span', { className: 'grow' }, `${e.id === me.id ? t('me') : e.nickname}: ${e.vote ? t(e.vote).toLowerCase() : t('withdrawn')}`),
    h('span', { className: 'soft small' }, moment(e.at)))))];
}

function svg(tag, props = {}, ...children) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
  el.append(...children);
  return el;
}

/** A line chart with one readout for all lines. A series is {css, name, values}, where null is no
 *  point. ticks are [index, text]; read(i) gives the readout's contents. With ranked, 1 is at the
 *  top and each step down is ten times as far, so the first places aren't squeezed together; null is then a level of its own at the bottom. */
function lineChart({ label, series, ticks, read, start, ceilingAt, ranked = false, onselect }) {
  const W = 340; const H = 200; const left = 44; const right = 8; const top = 10; const bottom = 24;
  const count = Math.max(1, series[0].values.length - 1);
  const highest = ceilingAt || Math.max(1, ...series.flatMap((s) => s.values));
  const unknown = ranked && series.some((s) => s.values.includes(null));
  const lowest = H - bottom - (unknown ? 24 : 0); // where the ranks end
  const step = [1, 2, 5, 10, 20, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000].find((n) => highest / n <= 4) || 50000;
  const ceiling = unknown ? 1000 : ranked ? [10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find((n) => n >= highest) || 10000 : Math.ceil(highest / step) * step;
  const x = (i) => left + (i / count) * (W - left - right);
  const y = ranked ? (v) => (v === null ? H - bottom : top + (Math.log(v) / Math.log(ceiling)) * (lowest - top)) : (v) => H - bottom - (v / ceiling) * (H - top - bottom);
  const chart = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', tabindex: 0, 'aria-label': label });
  const lines = [];
  if (ranked) lines.push(...[1, 10, 100, 1000].filter((v) => v < ceiling / 1.9), ceiling);
  else for (let v = 0; v <= ceiling; v += step) lines.push(v);
  if (unknown) lines.push(null);
  for (const v of lines) {
    chart.append(svg('line', { x1: left, x2: W - right, y1: y(v), y2: y(v), class: v === (unknown ? null : ranked ? ceiling : 0) ? 'axis' : 'grid' }),
      svg('text', { x: left - 6, y: y(v) + 4, 'text-anchor': 'end' }, v === null ? '< 3' : num(v)));
  }
  for (const [i, text] of ticks) {
    chart.append(svg('text', { x: x(i), y: H - 6, 'text-anchor': i === 0 ? 'start' : i === count ? 'end' : 'middle' }, text));
  }
  for (const s of series) {
    let run = [];
    let dotted = false;
    const finish = () => {
      if (run.length > 1) chart.append(svg('polyline', { points: run.join(' '), class: `line ${s.css}${dotted ? ' unsure' : ''}` }));
    };
    s.values.forEach((v, i) => {
      if (v === null && !ranked) return;
      const point = `${x(i)},${y(v)}`;
      const unsure = run.length > 0 && (v === null || s.values[i - 1] === null); // to or from the unknown
      if (run.length > 1 && unsure !== dotted) { finish(); run = [run.at(-1)]; }
      dotted = unsure;
      run.push(point);
    });
    finish();
  }
  const cross = svg('line', { y1: top, y2: H - bottom, class: 'cross' });
  const dots = series.map((s) => svg('circle', { r: 4.5, class: `dot ${s.css}` }));
  chart.append(cross, ...dots);
  const readout = h('p', { className: 'readout', ariaLive: 'polite' });
  let at = start;
  const select = (i) => {
    at = Math.max(0, Math.min(series[0].values.length - 1, i));
    cross.setAttribute('x1', x(at));
    cross.setAttribute('x2', x(at));
    series.forEach((s, k) => {
      const v = s.values[at];
      dots[k].setAttribute('cx', x(at));
      dots[k].setAttribute('cy', y(ranked ? v : v ?? 0));
      dots[k].setAttribute('visibility', v === null && !ranked ? 'hidden' : 'visible');
    });
    readout.replaceChildren(...read(at));
    onselect?.(at);
  };
  const follow = (e) => {
    const box = chart.getBoundingClientRect();
    select(Math.round((((e.clientX - box.left) / box.width) * W - left) / (W - left - right) * count));
  };
  chart.addEventListener('pointerdown', follow);
  chart.addEventListener('pointermove', follow);
  chart.addEventListener('keydown', (e) => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (move) { e.preventDefault(); select(at + move); }
  });
  select(start);
  return [readout, chart];
}

/** Babies and rank each year, one line per sex. 0 babies means fewer than 3, the smallest number that
 *  is published. */
/** How many have the name now, and were given it, as two numbers that are easy to mix up. */
function livingPart({ name, living, births, years: [first, latest] }, sexes) {
  if (!living) return null;
  const line = (sex, n) => h('b', {}, n === 1 ? t(`living_few_${sex}`) : t(`living_${sex}`, { n: num(n) }));
  const some = ['M', 'F'].filter((sex) => living[sex]).sort((a, b) => living[b] - living[a]);
  const given = sexes.reduce((sum, [sex]) => sum + births[sex].reduce((a, b) => a + b, 0), 0);
  return h('div', { className: 'living' }, h('h3', {}, t('living')),
    h('p', {}, some.length ? some.map((sex, i) => [i ? t('living_and') : '', line(sex, living[sex])]).flat() : t('living_none', { name })),
    h('p', { className: 'soft small' }, t('living_hint', { year: living.year }), given ? ` ${t('living_births', { first, latest, n: num(given) })}` : ''));
}

function popularityTab(info) {
  const [first, latest] = info.years;
  const sexes = [['M', 'boys'], ['F', 'girls']].filter(([sex]) => info.births[sex]);
  const alive = livingPart(info, sexes);
  if (!sexes.length) return [alive, h('p', { className: 'soft' }, t('no_births', { year: first }))];
  const ticks = [];
  for (let year = first; year <= latest; year += 10) ticks.push([year - first, String(year)]);
  const nr = (rank) => (rank ? t('nr', { rank: num(rank) }) : t('under3'));
  const babies = (n) => (n ? num(n) : t('under3'));
  const box = h('div', {});
  let at = latest - first; // the year stays when switching graph
  const draw = (kind) => {
    const [from, word] = kind === 'rank' ? [info.ranks, nr] : [info.births, babies];
    const series = sexes.map(([css, key]) => ({ css, name: t(key), values: from[css] }));
    box.replaceChildren(...lineChart({
      label: t(`g_${kind}_chart`, { name: info.name, first, latest }), series, ticks, start: at, ranked: kind === 'rank', onselect: (i) => { at = i; },
      read: (i) => [h('strong', {}, String(first + i)), ...series.map((s) => h('span', {}, h('span', { className: `key ${s.css}` }), `${s.name}: ${word(s.values[i])}`))],
    }), h('p', { className: 'soft small' }, t('drag_hint'), ' ', t(`g_${kind}_hint`)));
  };
  draw('babies');
  return [segmented([['babies', t('g_babies')], ['rank', t('g_rank')]], 'babies', draw), box, alive,
    h('details', {}, h('summary', {}, t('table')), h('table', {},
      h('thead', {}, h('tr', {}, h('th', {}, t('year')), sexes.map(([, key]) => [h('th', {}, t(key)), h('th', {}, t('g_rank'))]).flat())),
      h('tbody', {}, info.births[sexes[0][0]].map((_, i) => h('tr', {}, h('td', {}, String(first + i)),
        sexes.map(([sex]) => [h('td', {}, babies(info.births[sex][i])), h('td', {}, info.ranks[sex][i] ? num(info.ranks[sex][i]) : '–')]).flat())).reverse())))];
}

// ---------- progress ----------

const amount = (n, unit) => `${num(n)} ${TEXT[lang][`u_${unit}`][n === 1 ? 0 : 1]}`;
function duration(seconds) {
  const steps = [['minute', 60, 60], ['hour', 3600, 36], ['day', 86400, 14], ['week', 604800, 9], ['month', 2629800, 18], ['year', 31557600, Infinity]];
  const [unit, length] = steps.find(([, len, most]) => seconds / len < most);
  return amount(Math.max(1, Math.round(seconds / length)), unit);
}
const dateOf = (day, options) => new Date(day * 86400000).toLocaleDateString(locale(), { timeZone: 'UTC', ...options });

let progressOf = 'mine'; // names the filters let through, or all; kept while moving between pages

function progressPart(data) {
  const body = h('div', {});
  const draw = (pool) => {
    const p = data[pool];
    const done = p.agreed + p.ruled_out;
    const left = p.total - done;
    const percent = p.total ? (done / p.total).toLocaleString(locale(), { style: 'percent', maximumFractionDigits: done / p.total < 0.1 ? 1 : 0 }) : '–';
    const parts = ['agreed', 'ruled_out', 'partly', 'untouched'];
    const bar = h('div', { className: 'bar', role: 'img', ariaLabel: t('settled', { percent, done: num(done), total: num(p.total) }) },
      parts.filter((k) => p[k]).map((k) => { const el = h('span', { className: k }); el.style.flexGrow = p[k]; return el; }));
    const legend = h('ul', { className: 'legend-list small' }, parts.map((k) => h('li', {}, h('span', { className: `swatch ${k}` }), `${t(`p_${k}`)}: ${num(p[k])}`)));
    const daysLeft = p.per_day ? left / p.per_day : null;
    const note = !left ? 'eta_done' : p.per_day === null ? 'eta_few' : !p.per_day ? 'eta_idle' : daysLeft > 5 * 365 ? 'eta_far' : 'eta';
    body.replaceChildren(...[
      h('p', {}, h('strong', {}, t('settled', { percent, done: num(done), total: num(p.total) }))), bar, legend,
      h('p', {}, t(note, note === 'eta' ? { rate: num(Math.max(1, Math.round(p.per_day))), time: duration(daysLeft * 86400), date: dateOf(p.today + Math.ceil(daysLeft), { day: 'numeric', month: 'long', year: 'numeric' }) } : {})),
      p.my_left > 0 && data.pace && h('p', { className: 'soft' }, t('swiping', { n: num(p.my_left), time: p.my_left * data.pace < 3600 ? duration(p.my_left * data.pace) : amount(Math.round(p.my_left * data.pace / 3600), 'hour'), pace: data.pace.toLocaleString(locale(), { maximumFractionDigits: 1 }) })),
      ...(p.days.length ? leftChart(p, daysLeft) : []),
    ].filter(Boolean));
  };
  const pick = (pool) => { progressOf = pool; draw(pool); };
  if (!filtering()) progressOf = 'mine'; // the same as all, so there is nothing to choose
  draw(progressOf);
  return [h('h2', {}, t('progress')), filtering() && segmented([['mine', t('pool_mine')], ['all', t('pool_all')]], progressOf, pick), body];
}

/** Names left at the end of each day, and a dashed line on to when the group is through. */
function leftChart(p, daysLeft) {
  const first = p.days[0][0] - 1; // the day before the first answer: everything was left
  const past = p.today - first;
  const ahead = daysLeft === null || daysLeft > 5 * 365 ? 0 : Math.ceil(daysLeft);
  const perDay = new Map(p.days);
  const actual = []; const expected = [];
  let left = p.total;
  for (let i = 0; i <= past + ahead; i++) {
    left -= perDay.get(first + i) || 0;
    actual.push(i <= past ? left : null);
    expected.push(ahead && i >= past ? Math.max(0, Math.round(left - (i - past) * p.per_day)) : null);
  }
  const end = past + ahead;
  const label = (i) => dateOf(first + i, end > 300 ? { month: 'short', year: 'numeric' } : { day: 'numeric', month: 'short' });
  const ticks = [[0, label(0)], ...(end > 3 ? [[Math.round(end / 2), label(Math.round(end / 2))]] : []), [end, label(end)]];
  const series = [{ css: 'left', name: t('left_chart'), values: actual }, ...(ahead ? [{ css: 'left forecast', name: t('forecast'), values: expected }] : [])];
  return [h('div', { className: 'left-chart' }, lineChart({
    label: t('left_chart'), series, ticks, start: past, ceilingAt: p.total,
    read: (i) => [h('span', {}, h('span', { className: `key left${i > past ? ' forecast' : ''}` }), i > past ? `${t('forecast')} ` : '',
      t('on_day', { day: dateOf(first + i, { day: 'numeric', month: 'short', year: 'numeric' }), n: num(actual[i] ?? expected[i]) }))],
  }))];
}

// ---------- filters: conditions combined with and, or, not and parentheses ----------

const TYPES = {
  births: () => ({ span: 1, count: 'total', min: 3, max: null }), length: () => ({ min: 0, max: me.longest }),
  starts: () => ({ text: '' }), ends: () => ({ text: '' }), contains: () => ({ text: '' }), origin: () => ({ origins: [] }), theme: () => ({ themes: [] }),
  unisex: () => ({}), accents: () => ({}), double: () => ({}),
};
const spanText = (span) => (span === 1 ? t('span_1', { year: me.years[1] }) : span === 1000 ? t('span_all', { year: me.years[0] }) : t('span_n', { n: span }));
const small = (text) => text[0].toLowerCase() + text.slice(1);

/** One line saying what a condition does, or null while it isn't filled in. */
function summary(rule) {
  const { min, max } = rule;
  if (rule.type === 'births') {
    if (min === null && max === null) return null;
    const amount = t(min === null ? 's_most' : max === null ? 's_least' : 's_between', { min: num(min ?? 0), max: num(max ?? 0) });
    return `${amount} ${rule.span === 1 ? '' : `${t(`s_${rule.count}`)}, `}${small(spanText(rule.span))}`;
  }
  if (rule.type === 'length') return small(t(min === max ? 'letters_same' : 'letters', { min, max }));
  if (rule.type === 'origin') return rule.origins.map((o) => t(`o_${o}`)).join(` ${t('or')} `) || null;
  if (rule.type === 'theme') return rule.themes.map((x) => t(`m_${x}`)).join(` ${t('or')} `) || null;
  if ('text' in rule) return rule.text.split(/[\s,]+/).filter(Boolean).join(` ${t('or')} `) || null;
  return '';
}

/** Two handles on one track, for the shortest and longest name. */
function range(rule, highest, changed) {
  const label = h('p', { className: 'range-label' });
  const track = h('div', { className: 'track' });
  const handle = (key, name) => h('input', {
    type: 'range', min: 0, max: highest, step: 1, value: rule[key], ariaLabel: t(name),
    oninput: (e) => {
      const value = Number(e.target.value);
      rule[key] = key === 'min' ? Math.min(value, rule.max) : Math.max(value, rule.min);
      e.target.value = rule[key];
      draw();
      changed();
    },
  });
  const [low, high] = [handle('min', 'from'), handle('max', 'to')];
  function draw() {
    label.textContent = t(rule.min === rule.max ? 'letters_same' : 'letters', rule);
    track.style.setProperty('--from', rule.min / highest);
    track.style.setProperty('--to', rule.max / highest);
    low.classList.toggle('front', rule.min > highest / 2); // else both could get stuck at the end
  }
  draw();
  return [label, h('div', { className: 'range' }, track, low, high), h('div', { className: 'ends soft small' }, h('span', {}, '0'), h('span', {}, String(highest)))];
}

/** The numbers of the most popular name, number 10, ... so a limit can be put in proportion. */
function scale(rule) {
  const box = h('div', { className: 'scale' });
  let asked = 0;
  const update = async () => {
    const mine = ++asked;
    try {
      const { used, ranks } = await api('scale', { span: rule.span, count: rule.count });
      if (mine !== asked) return;
      box.replaceChildren(h('strong', {}, t('scale')), h('p', { className: 'small soft' }, t('scale_intro', { period: small(spanText(rule.span)) }),
        rule.span > 1 && rule.count !== 'total' ? ` ${t(`scale_${rule.count}`)}` : ''),
      h('table', {}, h('tbody', {}, ranks.map((x) => h('tr', {}, h('td', {}, t('nr', { rank: num(x.rank) })),
        h('td', { lang: 'da' }, x.name), h('td', {}, num(x.births)))))),
      h('p', { className: 'small soft' }, t('scale_used', { n: num(used) }), ' ', t('births_hint')));
    } catch { /* only a help text */ }
  };
  update();
  return { box, update };
}

function editor(rule, changed) {
  const mustOrNot = segmented([['must', t('must')], ['not', t('must_not')]], rule.not ? 'not' : 'must', (v) => { rule.not = v === 'not'; changed(); });
  if (rule.type === 'births') {
    const help = scale(rule);
    const explain = h('p', { className: 'soft small' });
    const counted = h('div', {}, h('p', { className: 'legend' }, t('counted')),
      segmented(['total', 'every', 'some'].map((c) => [c, t(`c_${c}`)]), rule.count, (c) => { rule.count = c; update(); }), explain);
    const update = (first) => {
      counted.hidden = rule.span === 1;
      explain.textContent = t(`ch_${rule.count}`);
      if (first !== true) { help.update(); changed(); }
    };
    const number = (key, name) => h('label', {}, t(name), h('input', {
      type: 'number', inputMode: 'numeric', min: 0, max: 10000000, value: rule[key] ?? '',
      oninput: (e) => { const n = parseInt(e.target.value, 10); rule[key] = n >= 0 ? n : null; changed(); },
    }));
    update(true);
    return [mustOrNot, h('label', {}, t('period'), h('select', { onchange: (e) => { rule.span = Number(e.target.value); update(); } },
      [1, 5, 10, 20, 1000].map((n) => h('option', { value: n, selected: n === rule.span }, spanText(n))))),
    counted, h('div', { className: 'pair gap' }, number('min', 'least'), number('max', 'most')), help.box];
  }
  if (rule.type === 'length') return [mustOrNot, ...range(rule, me.longest, changed)];
  if (rule.type === 'origin' || rule.type === 'theme') {
    const [field, all, label] = rule.type === 'origin' ? ['origins', ORIGINS, 'o_'] : ['themes', THEMES, 'm_'];
    return [mustOrNot, h('div', { className: 'chips' }, all.map((o) => h('button', {
      type: 'button', 'aria-pressed': String(rule[field].includes(o)),
      onclick: (e) => {
        rule[field] = rule[field].includes(o) ? rule[field].filter((x) => x !== o) : [...rule[field], o];
        e.currentTarget.setAttribute('aria-pressed', String(rule[field].includes(o)));
        changed();
      },
    }, t(label + o)))), h('p', { className: 'soft small' }, t(`h_${rule.type}`))];
  }
  if ('text' in rule) {
    return [mustOrNot, h('label', {}, t(`f_${rule.type}`), h('input', {
      type: 'text', value: rule.text, autocapitalize: 'none', autocomplete: 'off', spellcheck: false, maxLength: 200,
      oninput: (e) => { rule.text = e.target.value; changed(); },
    })), h('p', { className: 'soft small' }, t('h_text'))];
  }
  return [mustOrNot, h('p', { className: 'soft small' }, t(`h_${rule.type}`))];
}

const LIMIT = 60; // as on the server
const DEPTH = 7;
const sizeOf = (node) => 1 + (node.rules || []).reduce((sum, r) => sum + sizeOf(r), 0);
const depthOf = (node) => (node.rules ? 1 + Math.max(0, ...node.rules.map(depthOf)) : 0);

/** What a filter inside another one is called. */
const nameOf = (id) => {
  const own = me.filters.own.find((f) => f.id === id);
  return own ? titleOf(own) : STANDARD[id] ? t(`std_${id}`) : t('not_filled');
};
/** The whole expression in words, with parentheses; null when nothing takes part. */
function formula(node, outermost = true) {
  let text;
  if (node.type === 'use') text = nameOf(node.filter);
  else if (node.type !== 'group') {
    const what = summary(node);
    if (what === null) return null;
    text = `${t(`f_${node.type}`)}${what ? `: ${what}` : ''}`;
  } else {
    const parts = node.rules.filter((r) => r.on).map((r) => formula(r, false)).filter((p) => p !== null);
    if (!parts.length) return null;
    if (parts.length === 1) [text] = parts;
    else if (node.join === 'one') text = `${t('only_one')} (${parts.join(` ${t('c_any').toUpperCase()} `)})`;
    else text = parts.join(` ${t(`c_${node.join}`).toUpperCase()} `);
    if (parts.length > 1 && node.join !== 'one' && !(outermost && !node.not)) text = `(${text})`;
    else if (parts.length === 1 && node.not) text = `(${text})`;
  }
  return node.not ? `${t('not')} ${text}` : text;
}

/** The expression drawn as it is read: ((a AND b) OR c), each pair of parentheses as tall as what is inside it.
 *  With `on` its parts can be tapped: on.tap(part) and on.chosen(part), a part being {kind, node, i}. */
function expression(node, on = null, depth = 0) {
  const part = (kind, className, label, i, ...content) => {
    if (!on) return h('span', { className }, ...content);
    const what = { kind, node, i };
    return h('button', { type: 'button', className, ariaLabel: label, 'aria-pressed': String(on.chosen(what)), onclick: () => on.tap(what) }, ...content);
  };
  const not = node.not && h('b', { className: 'not' }, t('not'));
  if (node.type === 'use') return part('rule', 'term', null, 0, not, not && ' ', h('b', {}, nameOf(node.filter)));
  if (node.type !== 'group') {
    const what = summary(node);
    return part('rule', `term${what === null ? ' unfilled' : ''}`, null, 0, not, not && ' ', h('b', {}, t(`f_${node.type}`)), what === null ? ': …' : what && `: ${what}`);
  }
  const rules = on ? node.rules : node.rules.filter((r) => r.on);
  const one = node.join === 'one' && rules.length > 1;
  const inside = h('span', { className: 'expression' }, rules.flatMap((r, i) => [
    i > 0 && part('join', `op ${node.join}`, null, i, t(node.join === 'all' ? 'c_all' : 'c_any').toUpperCase()), expression(r, on, depth + 1)]),
  on && depth > 0 && !rules.length && part('add', 'op', t('add_inside'), 0, '＋'));
  if (!depth && !node.not && !one) return inside;
  const side = (name) => part('group', `paren ${name}`, `${t('paren')}: ${formula(node) || t('not_filled')}`, 0);
  return h('span', { className: `group level${depth % 4}${on?.chosen({ kind: 'group', node, i: 0 }) ? ' chosen' : ''}` },
    (not || one) && h('span', { className: 'before' }, not, one && h('b', { className: 'small' }, t('only_one'))),
    side('left'), inside, side('right'));
}

const filtering = () => me.filters.standard.length > 0 || me.filters.own.some((f) => f.on);
const titleOf = (own) => own.name || formula(own) || t('not_filled');

/** Saves the filters and throws away the cards that were picked by the old ones. */
async function saveFilters(filters) {
  const data = await api('filters', filters);
  me.filters = data.filters;
  generation++;
  filling = null;
  queue = [];
  past = [];
  remaining = data.remaining;
  if (tab === 'swipe') swipePage(); // the page was changed before the answer came
}

let making = null; // the filter being made: {filter, at: its place among my own, or null, typed: the expression while it is typed}

/** Which names to show: switches only. Making a filter has its own page. */
function filtersPage() {
  const boss = me.owner === me.id; // the filters are the group's; one person decides on them
  if (making && boss) return makerPage();
  making = null;
  const mine = ++view;
  const f = structuredClone(me.filters);
  const submit = h('button', { type: 'button', className: 'btn main', onclick: run(async () => { await saving; if (tab === 'filters') open(starting ? 'settings' : 'swipe'); }) }, '…');
  const overview = h('p', { className: 'soft small', ariaLive: 'polite' }, '…');
  let counted = null; // {total, left}: all the names, and those not answered yet
  const tell = (left) => {
    if (counted) overview.textContent = t(`all_${me.gender}`, { total: num(counted.total), left: num(counted.left), n: num(left) });
    submit.textContent = left ? t(starting ? 'next_n' : 'show_n', { n: num(left) }) : t('show_none');
    submit.disabled = !left;
  };

  let saving = Promise.resolve();
  let waiting = false;
  function save() { // one at a time; clicks while one is on its way are saved together
    if (waiting) return;
    waiting = true;
    saving = saving.then(async () => {
      waiting = false;
      if (!me) return;
      try {
        await saveFilters(f);
        if (mine === view && !waiting) tell(remaining);
      } catch (e) {
        failed(e);
        if (mine === view) open('filters'); // back to what is saved
      }
    });
  }

  const counters = new Map(); // key or place -> writes how many names it hides
  const row = (id, title, hint, on, onchange, edit) => {
    const count = h('span', {});
    counters.set(id, (n) => { count.textContent = `${hint ? ' · ' : ''}${t('hides', { n: num(n) })}`; });
    return h('li', { className: 'pick' }, h('label', {},
      h('input', { type: 'checkbox', className: 'switch', role: 'switch', checked: on, disabled: !boss, onchange: (e) => { onchange(e.target.checked); save(); } }),
      h('span', {}, title, h('span', { className: 'soft small' }, hint, count))), edit);
  };
  const [first, latest] = me.years;
  const standard = Object.keys(STANDARD).map((key) => row(key, t(`std_${key}`), t(`std_${key}_hint`, { first, latest }), f.standard.includes(key), (on) => {
    f.standard = on ? [...f.standard, key] : f.standard.filter((k) => k !== key);
  }));
  const make = (at, composite) => { making = { filter: at === null ? newFilter(composite) : structuredClone(f.own[at]), at }; makerPage(); };
  const own = f.own.map((filter, i) => row(i, h('span', { className: 'drawn' }, filter.name, formula(filter) ? expression(filter) : t('not_filled')), '', filter.on, (on) => { filter.on = on; },
    boss && h('button', { type: 'button', className: 'edit', ariaLabel: t('edit_own', { name: titleOf(filter) }), onclick: run(async () => { await saving; make(i); }) }, '✎')));

  const explain = h('p', { className: 'soft small' });
  const period = h('div', {}, segmented([['year', t('p_year', { year: latest })], ['ten', t('p_ten')], ['all', t('p_all', { year: first })]], f.period, (p) => { f.period = p; save(); }));
  const gaps = h('p', { className: 'soft small' }, t('alphabet_gaps'));
  const ordered = (order) => { f.order = order; explain.textContent = t(`order_${order}`); period.hidden = order !== 'popular'; gaps.hidden = order !== 'alphabet' || me.members.length === 1; };
  ordered(f.order);
  const orders = segmented(['random', 'popular', 'alphabet', 'smart'].map((o) => [o, t(o)]), f.order, (o) => { ordered(o); save(); });
  orders.classList.add('four');

  show(h('h1', {}, t('filters')), h('p', { className: 'soft' }, boss ? t(starting ? 'filters_start' : me.members.length > 1 ? 'filters_boss' : 'filters_alone') : t('filters_other', { name: me.members.find((m) => m.id === me.owner)?.nickname })),
    h('h2', {}, t('filter_title')), overview, h('ul', { className: 'picks' }, standard),
    [[false, 'own', 'own_new', 'own_none'], [true, 'composite', 'composite_new', 'composite_none']].map(([composite, title, fresh, hint]) => {
      const rows = own.filter((_, i) => f.own[i].composite === composite);
      return [h('h2', {}, t(title)), rows.length ? h('ul', { className: 'picks' }, rows) : h('p', { className: 'soft small' }, t(boss ? hint : 'none')),
        boss && h('button', { type: 'button', className: 'btn add', onclick: run(async () => { await saving; make(null, composite); }) }, `＋ ${t(fresh)}`)];
    }).flat(),
    h('h2', {}, t('order')), orders, explain, gaps, period, me.members.length > 1 && h('p', { className: 'soft small' }, t('split')),
    h('div', { className: 'stick' }, submit));
  api('count', {}).then((data) => {
    if (mine !== view) return;
    counted = data;
    tell(submit.textContent === '…' ? data.remaining : remaining);
    for (const [id, write] of counters) write(typeof id === 'number' ? data.own[id] : data.standard[id]);
  }).catch((e) => { if (mine === view) { submit.textContent = t(starting ? 'settings' : 'swipe'); failed(e); } });
}

/** Making or changing one filter: the expression on top, and below it whatever was tapped in it.
 *  Nothing is saved or used before the button is pressed. */
function makerPage() {
  const mine = ++view;
  const { filter: root, at } = making;
  const { composite } = root;
  const board = h('div', { className: 'board' });
  const panel = h('div', {});
  const above = h('div', { className: 'typed' }); // where the expression is typed
  const gives = h('p', { className: 'soft', ariaLive: 'polite' });
  const shown = new Map(); // node -> how many names it leaves on its own
  let count = null; // writes that number for what is being changed
  let chosen = null; // {kind: rule, group, join (before number i of the group) or add (to the group), node, i}
  let wrong = false; // what is typed isn't an expression
  let asked = 0;
  let timer;
  // all filters by name; one that would end up in itself can't be used
  const usable = (own) => own.id !== root.id && !uses(own, root.id, me.filters.own);
  const names = () => [...me.filters.own.map((own) => ({ id: usable(own) && own.id, name: titleOf(own) })), ...Object.keys(STANDARD).map((id) => ({ id, name: t(`std_${id}`) }))];

  const leave = () => { making = null; open('filters'); };
  const name = h('input', { type: 'text', value: root.name, maxLength: 40, autocomplete: 'off', oninput: (e) => { root.name = e.target.value.trim(); } });
  const submit = h('button', { type: 'button', className: 'btn main', onclick: run(async () => {
    const own = structuredClone(me.filters.own);
    if (at === null) own.push(root); else own[at] = root;
    await saveFilters({ ...me.filters, own });
    leave();
    main.querySelectorAll('.edit')[at ?? own.length - 1]?.scrollIntoView({ block: 'center' });
  }) }, t('own_save'));

  const nodes = (node) => [node, ...(node.rules || []).flatMap(nodes)];
  const parentOf = (node) => nodes(root).find((g) => g.rules?.includes(node));
  const recount = (wait = 150) => { // the numbers always follow what is on the page
    const text = formula(root);
    submit.disabled = !text || wrong;
    name.placeholder = (text || '').slice(0, 60);
    clearTimeout(timer);
    const number = ++asked;
    timer = setTimeout(async () => {
      const order = nodes(root);
      try {
        const { each } = await api('draft', { filter: root });
        if (number !== asked || mine !== view) return;
        gives.textContent = each[0] === null || wrong ? '' : t('gives', { n: num(each[0]) });
        order.forEach((node, i) => shown.set(node, each[i]));
        count?.();
      } catch (e) { if (number === asked && mine === view) failed(e); }
    }, wait);
  };

  const choose = (kind, node, i = 0) => { chosen = kind && { kind, node, i }; draw(); };
  /** Does a change to the tree, unless it would grow beyond what the server keeps. */
  function edit(change) {
    const before = structuredClone(root.rules);
    change();
    if (sizeOf(root) - 1 > LIMIT || depthOf(root) - 1 > DEPTH) {
      root.rules = before;
      chosen = null;
      toast(t('too_many'));
    }
    draw();
    recount(0);
  }
  /** Takes something out, along with parentheses that are left empty. */
  function take(node) {
    const parent = parentOf(node);
    parent.rules.splice(parent.rules.indexOf(node), 1);
    if (parent !== root && !parent.rules.length) take(parent);
  }
  /** Puts two things from the same place in parentheses of their own, and asks how they belong together. */
  const pair = (first, second) => edit(() => {
    const parent = parentOf(first);
    const group = { ...newGroup([first, second]), join: parent.join === 'all' ? 'all' : 'any' };
    parent.rules[parent.rules.indexOf(first)] = group;
    parent.rules.splice(parent.rules.indexOf(second), 1);
    chosen = { kind: 'join', node: group, i: 1 };
  });
  const button = (text, onclick, className = 'btn') => h('button', { type: 'button', className, onclick }, text);
  const textOf = (node) => (node === root ? t('outside') : formula(node)?.slice(0, 40) || t(node.type === 'group' ? 'paren' : `f_${node.type}`));
  const list = (label, options, pick) => options.length > 0 && h('select', { ariaLabel: label, onchange: (e) => pick(options[Number(e.target.value)]) },
    h('option', { value: '' }, label), options.map((o, i) => h('option', { value: i }, textOf(o))));

  /** Put in parentheses with something, move to other ones, or remove. */
  function tools(node) {
    const removing = button(t(node.type === 'group' ? 'remove_group' : 'remove'), () => edit(() => { take(node); chosen = null; }), 'link small');
    if (!composite) return removing;
    const parent = parentOf(node);
    const within = new Set(nodes(node));
    return h('div', { className: 'tools' },
      parent.rules.length > 2 && list(t('pair_with'), parent.rules.filter((r) => r !== node), (other) => (parent.rules.indexOf(node) < parent.rules.indexOf(other) ? pair(node, other) : pair(other, node))),
      list(t('move'), nodes(root).filter((g) => g.type === 'group' && g !== parent && !within.has(g)), (to) => edit(() => { to.rules.push(node); parent.rules.splice(parent.rules.indexOf(node), 1); if (parent !== root && !parent.rules.length) take(parent); })),
      node.type === 'group' && button(t('unwrap'), () => edit(() => { parent.rules.splice(parent.rules.indexOf(node), 1, ...node.rules); chosen = null; }), 'link small'),
      removing);
  }

  const joins = (group) => segmented((composite ? ['all', 'any', 'one'] : ['all', 'any']).map((j) => [j, t(`join_${j}`)]), group.join, (j) => { group.join = j; drawBoard(); recount(0); });
  const number = (node) => {
    const line = h('p', { className: 'soft small' });
    count = () => { const n = shown.get(node); line.textContent = n === undefined ? '…' : n === null ? t('not_filled') : t('alone', { n: num(n) }); };
    count();
    return line;
  };

  const toTyping = () => composite && button(t('by_typing'), () => typed(), 'link');

  /** What can be done with the part that is chosen. */
  function choices() {
    count = null;
    if (!root.rules.length || chosen?.kind === 'add') {
      const group = chosen?.node || root;
      const add = (node, next) => edit(() => { group.rules.push(node); chosen = next && { kind: next, node, i: 0 }; });
      const use = (id, label) => button(label, () => add({ type: 'use', on: true, not: false, filter: id }, null), '');
      return [h('h2', {}, t(group !== root ? 'add_inside' : root.rules.length ? (composite ? 'add_use' : 'add_filter') : composite ? 'composite_first' : 'own_first')), h('div', { className: 'chips' },
        !composite ? Object.keys(TYPES).map((type) => button(t(`f_${type}`), () => add({ type, on: true, not: false, ...TYPES[type]() }, 'rule'), ''))
          // not itself, nor anything that uses it
          : [...me.filters.own.filter(usable).map((own) => use(own.id, `★ ${titleOf(own)}`)),
            ...Object.keys(STANDARD).map((id) => use(id, t(`std_${id}`))),
            root.rules.length > 0 && button(`( ) ${t('add_group')}`, () => add(newGroup(), 'add'), 'special')]),
      !root.rules.length && toTyping(),
      root.rules.length > 0 && button(t('cancel'), () => choose(null))];
    }
    const more = button(`＋ ${t(composite ? 'add_use' : 'add_filter')}`, () => choose('add', root), 'btn add');
    if (!chosen) return [h('p', { className: 'soft small' }, t(composite ? 'tap_hint' : 'tap_hint_simple')), more, toTyping()];
    const { kind, node, i } = chosen;
    const done = button(t('done'), () => choose(null));
    if (kind === 'join') {
      return [h('h2', {}, t('how_join')), joins(node), composite && node.rules.length > 2 && [h('p', { className: 'soft small' }, t('join_scope')),
        button(`( ) ${t('pair')}`, () => pair(node.rules[i - 1], node.rules[i])), h('p', { className: 'soft small' }, `(${textOf(node.rules[i - 1])} ${t(node.join === 'all' ? 'c_all' : 'c_any').toUpperCase()} ${textOf(node.rules[i])})`)], done].flat();
    }
    if (kind === 'group') {
      return [h('h2', {}, t('paren')), number(node),
        segmented([['must', t('must')], ['not', t('must_not')]], node.not ? 'not' : 'must', (v) => { node.not = v === 'not'; drawBoard(); recount(0); }),
        node.rules.length > 1 && h('div', { className: 'gap' }, joins(node)), button(`＋ ${t('add_inside')}`, () => choose('add', node), 'btn add'), node !== root && tools(node), done];
    }
    if (node.type === 'use') {
      const own = me.filters.own.find((f) => f.id === node.filter);
      return [h('h2', {}, nameOf(node.filter)), own ? h('div', { className: 'drawn' }, expression(own)) : STANDARD[node.filter] && h('p', { className: 'soft small' }, t(`std_${node.filter}_hint`, { first: me.years[0], latest: me.years[1] })), number(node),
        segmented([['must', t('must')], ['not', t('must_not')]], node.not ? 'not' : 'must', (v) => { node.not = v === 'not'; drawBoard(); recount(0); }), tools(node), done];
    }
    return [h('h2', {}, t(`f_${node.type}`)), number(node), ...editor(node, () => { drawBoard(); recount(); }), tools(node), done];
  }

  function drawBoard() {
    const focus = board.contains(document.activeElement);
    const at = board.scrollTop;
    board.hidden = !root.rules.length;
    board.classList.toggle('stale', wrong);
    board.classList.toggle('still', making.typed !== undefined);
    board.replaceChildren(expression(root, making.typed !== undefined ? null : {
      tap: ({ kind, node, i }) => { const again = chosen?.node === node && chosen.kind === kind && chosen.i === i; choose(again ? null : kind, node, i); },
      chosen: ({ kind, node, i }) => chosen?.node === node && chosen.kind === kind && chosen.i === i,
    }));
    board.scrollTop = at;
    if (focus) (board.querySelector('[aria-pressed=true]') || board.querySelector('button'))?.focus({ preventScroll: true });
  }
  /** The expression as text. What is drawn below it is what was understood, and only that can be saved. */
  function typing() {
    const words = { and: t('c_all').toUpperCase(), or: t('c_any').toUpperCase(), not: t('not'), one: t('only_one') };
    making.typed ??= writeExpression(root, names(), words);
    const problem = h('p', { id: 'problem', ariaLive: 'polite' });
    const choice = h('div', { className: 'chips choice', role: 'group', ariaLabel: t('filter_title') });
    let begun = null; // what the word at the cursor could become
    const complete = () => {
      begun = field.selectionStart === field.selectionEnd ? suggest(field.value.slice(0, field.selectionStart), names(), words) : null;
      const texts = begun ? begun.items : written(names()).filter((n) => n.id).map((n) => n.text);
      choice.replaceChildren(...texts.map((text, i) => button(text, () => insert(text, begun?.from), begun && !begun.exact && !i ? 'first' : '')));
      choice.scrollTop = 0;
    };
    const field = h('textarea', { rows: 3, value: making.typed, maxLength: 4000, autocapitalize: 'none', autocomplete: 'off', spellcheck: false, placeholder: t('typed_example'), oninput: () => read(),
      onclick: () => complete(), onkeyup: (e) => { if (/^(Arrow|Home|End)/.test(e.key)) complete(); },
      onkeydown: (e) => { // the first suggestion
        if (!['Enter', 'Tab'].includes(e.key) || e.shiftKey || e.isComposing || !begun || begun.exact) return;
        e.preventDefault();
        insert(begun.items[0], begun.from);
      } });
    field.setAttribute('autocorrect', 'off');
    field.setAttribute('aria-describedby', 'problem');
    const back = button(t('by_tapping'), () => { delete making.typed; draw(); }, 'link');
    const read = (wait) => {
      making.typed = field.value;
      complete();
      let message = '';
      let unfinished = false;
      try {
        Object.assign(root, readExpression(field.value, names()));
      } catch (e) {
        if (e.what === undefined) throw e;
        const midway = begun && !begun.exact;
        unfinished = midway || ['missing', 'unclosed'].includes(e.message);
        message = midway ? t('x_midway') : t(`x_${e.message}`, { what: e.what });
      }
      wrong = !!message;
      problem.textContent = message;
      problem.className = `problem${unfinished ? ' soft' : ''}`;
      field.setAttribute('aria-invalid', String(wrong && !unfinished));
      back.disabled = wrong;
      if (wrong) gives.textContent = '';
      drawBoard();
      recount(wait);
    };
    /** Puts text where the cursor is, or instead of the word that is begun, with spaces around it. */
    const insert = (text, from = field.selectionStart) => {
      if (text === ')') while (field.value[from - 1] === ' ') from--;
      const before = field.value.slice(0, from);
      const after = field.value.slice(field.selectionEnd);
      const open = text.endsWith('(');
      field.setRangeText((before && !/[\s(]$/.test(before) && text !== ')' ? ' ' : '') + text + (open || /^[\s)]/.test(after) ? '' : ' '), from, field.selectionEnd, 'end');
      field.focus();
      read();
    };
    const operators = [words.and, words.or, words.not, '(', ')', `${words.one} (`].map((x) => button(x === `${words.one} (` ? words.one : x, () => insert(x), 'special'));
    read(0);
    above.replaceChildren(h('label', {}, t('typed'), field), problem, h('div', { className: 'chips operators' }, operators), choice);
    return [h('p', { className: 'soft small' }, t('typed_hint')), back];
  }

  function draw() {
    if (making.typed !== undefined) {
      chosen = null;
      panel.className = 'panel';
      panel.replaceChildren(...typing());
      return;
    }
    above.replaceChildren();
    drawBoard();
    panel.className = chosen || !root.rules.length ? 'panel' : '';
    panel.replaceChildren(...choices().filter(Boolean));
    if (!chosen || !panel.isConnected) return;
    // bring what was opened into view, but never so far that it starts under the expression
    const room = panel.getBoundingClientRect();
    main.scrollTop += Math.max(0, Math.min(room.bottom - submit.parentNode.getBoundingClientRect().top + 12, room.top - board.getBoundingClientRect().bottom - 12));
  }
  const typed = () => { making.typed = undefined; panel.replaceChildren(...typing()); panel.className = 'panel'; above.querySelector('textarea').focus(); };
  draw();
  show(h('button', { type: 'button', className: 'link', onclick: leave }, `‹ ${t('back')}`),
    h('h1', {}, t(at !== null ? 'own_edit' : composite ? 'composite_new' : 'own_new')), above, board, gives, panel,
    h('label', {}, t('own_name'), name),
    at !== null && h('button', { type: 'button', className: 'link', onclick: run(async () => {
      const user = me.filters.own.find((f) => usedIn(f).includes(root.id));
      if (user) { toast(t('in_use', { name: titleOf(user) })); return; }
      if (!confirm(t('delete_sure'))) return;
      await saveFilters({ ...me.filters, own: me.filters.own.filter((_, i) => i !== at) });
      leave();
    }) }, t('delete_own')),
    h('div', { className: 'stick' }, submit));
  recount(0);
}

// ---------- group ----------

async function settingsPage(at) {
  const mine = ++view;
  const [state, data] = await Promise.all([api('me'), api('lists')]);
  if (mine !== view) return;
  me = state;
  const danger = me.people.length > 0 && !me.recovery && me.devices.length < 2 && !me.lost;
  const owner = me.people.find((m) => m.id === me.owner)?.nickname;
  show(h('h1', {}, t('settings')), lostPart(mine),
    installPart(),
    h('h2', { id: 'members' }, t('members')),
    h('ul', { className: 'names people-list' }, me.people.map((m) => h('li', {},
      h('div', { className: 'grow' }, h('span', { className: 'n' }, m.nickname + (m.id === me.id ? ` (${t('you')})` : '')),
        h('p', { className: 'soft small' }, [m.id === me.owner ? t('owner_is') : m.may_invite && t('may_invite'),
          m.joined === null ? (m.until ? t('waiting_for', { date: shortDate(m.until) }) : t('waiting_none')) : null,
          m.invited_by !== null && m.invited_by !== me.owner && t('invited_by', { name: me.people.find((x) => x.id === m.invited_by)?.nickname ?? '?' }),
          (m.joined !== null || data.voted[m.id]) && t('voted', { n: num(data.voted[m.id] || 0) })].filter(Boolean).join(' · '))),
      m.id !== me.id && !me.lost && (me.owner === me.id || (m.joined === null && m.invited_by === me.id && me.may_invite)) && h('button', { type: 'button', className: 'btn small-btn', onclick: () => personDialog(m) }, t('edit_person'))))),
    me.may_invite && !me.lost && h('button', { type: 'button', className: 'btn main', onclick: () => inviteDialog() }, t('invite_person')),
    me.lost ? null : [h('h2', { id: 'devices' }, t('devices')),
      danger && h('p', { className: 'warning' }, me.owner === me.id ? t('recovery_none_owner') : t('recovery_none', { name: owner })),
      h('ul', { className: 'names people-list' }, me.devices.map((d) => h('li', {}, h('div', { className: 'grow' }, h('b', {}, (d.device || t('device_unknown')) + (d.this ? ` (${t('this_device')})` : '')),
        h('p', { className: 'soft small' }, [d.created && t('device_added', { date: shortDate(d.created) }), d.used && t('device_used', { date: shortDate(d.used) })].filter(Boolean).join(' · '))),
      !d.this && h('button', { type: 'button', className: 'btn small-btn', onclick: run(async () => {
        if (!confirm(t('log_out_sure'))) return;
        await api('logout', { device: d.id });
        open('settings', 'devices');
      }) }, t('log_out'))))),
      h('button', { type: 'button', className: 'btn', onclick: run(async () => linkDialog(t('add_device'), await api('invite', { kind: 'device' }), t('link_device'), true)) }, t('add_device')),
      me.devices.length > 2 && h('button', { type: 'button', className: 'btn', onclick: run(async () => {
        if (!confirm(t('log_out_sure'))) return;
        await api('logout', { device: 'others' });
        open('settings', 'devices');
      }) }, t('log_out_others')),
      h('h3', {}, t('recovery')), h('p', { className: 'soft small' }, t(me.recovery ? 'recovery_have' : 'recovery_hint')),
      h('button', { type: 'button', className: 'btn', onclick: run(() => recoveryDialog()) }, t(me.recovery ? 'recovery_new' : 'recovery_make'))],
    h('h2', {}, t('looking_for')),
    segmented(genders(), me.gender, async (gender) => {
      try {
        me = await api('group', { gender });
        generation++;
        filling = null;
        queue = [];
        past = [];
        remaining = null;
      } catch (e) { failed(e); open('settings'); }
    }),
    h('p', { className: 'soft small' }, t('looking_hint')),
    me.owner === me.id ? [revealChoice(me.reveal, async (reveal) => {
      try {
        me = await api('group', { reveal });
        generation++;
        filling = null;
        queue = []; // the cards show answers, or no longer do
        toast(t('saved'));
      } catch (e) { failed(e); open('settings'); }
    }),
      h('p', { className: 'soft small' }, t('reveal_all'))]
      : [h('h2', {}, t('reveal')), h('p', {}, t(`reveal_${me.reveal}`), h('br'), h('span', { className: 'soft small' }, t(`reveal_${me.reveal}_hint`))),
        h('p', { className: 'soft small' }, t('reveal_other', { name: me.members.find((m) => m.id === me.owner)?.nickname }))],
    syncPart(), backupPart(), lookPart(), h('h2', {}, t('language')), languages(),
    h('h2', {}, t('privacy')), me.code && h('p', { className: 'soft small' }, `${t('group_id')}: ${me.code} (`,
      h('button', { type: 'button', className: 'link inline', onclick: () => dialogue(t('group_id'), (done) => [h('p', {}, t('group_id_hint')), closing(done, 'close')]) }, t('what_is_this')), ')'), h('p', { className: 'soft small' }, t('unused')), privacyLink(),
    h('h2', {}, t('app')),
    h('p', { className: 'soft small' }, t('source'), ' ',
      h('a', { href: OFFICIAL, rel: 'noopener', target: '_blank' }, t('source_link')), '. ',
      me.updated && `${t('source_date', { date: date(me.updated) })} `, t('source_top'), ' (', h('a', { href: BY_SA, rel: 'noopener', target: '_blank' }, 'CC BY-SA 4.0'), ').'),
    h('p', { className: 'small' }, h('a', { href: `${place.server()}/source`, rel: 'noopener', target: '_blank' }, t('code_link'))),
    advancedPart(), serverPart(),
    h('button', {
      className: 'btn', onclick: run(async () => {
        const others = me.people.filter((m) => m.id !== me.id && m.joined !== null);
        let heir;
        if (me.owner === me.id && others.length > 1) {
          heir = await chooseDialog(t('heir'), others);
          if (!heir) return;
        } else [heir] = others;
        const what = !others.length ? t('leave_last') : me.owner === me.id ? t('leave_owner', { name: heir.nickname }) : t('leave_sure');
        if (!await dialogue(t('leave'), (done) => [h('p', {}, what), saveButton(), h('button', { type: 'button', className: 'btn danger', onclick: () => done(true) }, t('leave')), closing(done, 'cancel')])) return;
        await api('leave', { owner: heir?.id });
        me = null;
        kept.set('surname', '');
        welcome();
      }),
    }, t('leave')),
    starting && h('div', { className: 'stick' }, h('button', { className: 'btn main', onclick: run(async () => {
      // asked once, as losing the phone would mean losing control of the group
      if (!me.recovery && !askedRecovery) { askedRecovery = true; if (await recoveryDialog(true)) return; }
      open('swipe');
    }) }, t('begin'))));
  if (at) document.getElementById(at).scrollIntoView();
}

let askedRecovery = false;
const shortDate = (at) => day(at * 1000);

/** A dialog; done(value) closes it, and the promise gives that value. */
function dialogue(title, draw) {
  return new Promise((resolve) => {
    let result;
    const done = (value) => { result = value; dialog.close(); };
    const dialog = h('dialog', { ariaLabel: title, onclose: () => { dialog.remove(); resolve(result); } });
    dialog.append(h('div', { className: 'about' }, h('h2', {}, title), ...[draw(done)].flat(3).filter(Boolean)));
    document.body.append(dialog);
    dialog.showModal();
  });
}
const closing = (done, label = 'done') => h('button', { type: 'button', className: 'btn', onclick: () => done() }, t(label));
const chooseDialog = (title, people) => dialogue(title, (done) => [people.map((m) => h('button', { type: 'button', className: 'btn', onclick: () => done(m) }, m.nickname)), closing(done, 'cancel')]);

function picture(text) {
  const rows = qr(text);
  const size = rows.length + 8;
  const canvas = h('canvas', { width: size * 8, height: size * 8, className: 'qr', role: 'img', ariaLabel: t('show_qr') });
  const c = canvas.getContext('2d');
  c.fillStyle = '#fff'; c.fillRect(0, 0, size * 8, size * 8);
  c.fillStyle = '#000';
  rows.forEach((row, y) => row.forEach((on, x) => { if (on) c.fillRect((x + 4) * 8, (y + 4) * 8, 8, 8); }));
  return canvas;
}
/** Everything about passing a link on. It can't be shown again: only this phone has the secret. */
const linkDialog = (title, { link }, hint, atOnce = false) => dialogue(title, (done) => {
  const code = picture(link);
  code.hidden = !atOnce;
  const share = place.canShare && h('button', { type: 'button', className: 'btn main', onclick: run(async () => {
    try { await place.share({ title: t('app'), text: t('share_text'), url: link }); } catch (e) { if (e.name !== 'AbortError') throw e; }
  }) }, t('share'));
  return [h('p', {}, hint), atOnce ? null : share, copyButton(t('copy_link'), link, !share && !atOnce),
    !atOnce && h('button', { type: 'button', className: 'btn', onclick: () => { code.hidden = !code.hidden; } }, t('show_qr')), code, h('p', { className: 'soft small' }, t('link_lost')), closing(done)];
}).then(() => { if (tab === 'settings' && !nav.hidden) open('settings', atOnce ? 'devices' : 'members'); });

async function makeLink(body, name) {
  const made = await api('invite', { kind: 'join', ...body });
  return linkDialog(t('link_for', { name }), made, t('link_hint', { name, date: shortDate(Date.now() / 1000 + 7 * 86400) }));
}
function inviteDialog() {
  const name = h('input', { type: 'text', maxLength: 30, required: true, autocomplete: 'off' });
  const may = h('input', { type: 'checkbox' });
  return dialogue(t('invite_person'), (done) => h('form', { onsubmit: run(async () => {
    const typed = name.value.trim();
    const made = makeLink({ nickname: typed, may_invite: may.checked }, typed);
    await Promise.race([made, new Promise((go) => { const look = setInterval(() => { if (document.querySelectorAll('dialog').length > 1) { clearInterval(look); go(); } }, 20); made.catch(() => clearInterval(look)); })]);
    done();
  }) }, h('label', {}, t('invite_name'), name),
  me.owner === me.id && h('label', { className: 'check' }, may, h('span', {}, t('invite_may'), h('span', { className: 'soft small' }, t('invite_may_hint')))),
  h('button', { className: 'btn main' }, t('make_link')), closing(done, 'cancel')));
}
function personDialog(m) {
  const mine = me.owner === me.id;
  const act = (sure, work) => (done) => run(async () => { if (sure && !confirm(sure)) return; await work(); done(); open('settings', 'members'); });
  const name = h('input', { type: 'text', maxLength: 30, required: true, value: m.nickname });
  const vars = { name: m.nickname };
  return dialogue(m.nickname, (done) => [
    h('button', { type: 'button', className: 'btn main', onclick: run(async () => {
      if (m.joined !== null && !confirm(t('new_link_sure', vars))) return;
      done();
      await makeLink({ member: m.id }, m.nickname);
    }) }, t('new_link')),
    mine && [h('form', { onsubmit: act(null, () => api('member', { member: m.id, nickname: name.value }))(done) }, h('label', {}, t('invite_name'), name), h('button', { className: 'btn' }, t('rename'))),
      h('label', { className: 'check' }, h('input', { type: 'checkbox', checked: m.may_invite, onchange: run(async (e) => { const { checked } = e.target; await api('member', { member: m.id, may_invite: checked }); }) }), h('span', {}, t('invite_may'), h('span', { className: 'soft small' }, t('invite_may_hint')))),
      m.joined !== null && h('button', { type: 'button', className: 'btn', onclick: act(t('hand_over_sure', vars), () => api('member', { member: m.id, owner: true }))(done) }, t('hand_over', vars))],
    h('button', { type: 'button', className: 'btn danger', onclick: act(t('remove_sure', vars), () => api('remove', { member: m.id }))(done) }, t('remove_person')),
    closing(done)]).then(() => { if (tab === 'settings' && !document.querySelector('dialog')) open('settings', 'members'); });
}
/** True when it was made. first: asked when the group starts, and can be skipped. */
async function recoveryDialog(first = false) {
  if (first && !await dialogue(t('recovery'), (done) => [h('p', {}, t('recovery_hint')), h('button', { type: 'button', className: 'btn main', onclick: () => done(true) }, t('recovery_make')), closing(done, 'skip')])) return false;
  const { secret } = await api('invite', { kind: 'recovery' });
  const letter = t('recovery_text', { server: place.host(), code: secret });
  await dialogue(t('recovery'), (done) => [h('p', {}, t('recovery_hint')), h('div', { className: 'code' }, secret), copyButton(t('copy_code'), secret, true),
    place.canShare && h('button', { type: 'button', className: 'btn', onclick: run(async () => { try { await place.share({ title: t('recovery_subject'), text: letter }); } catch (e) { if (e.name !== 'AbortError') throw e; } }) }, t('share_code')),
    h('a', { className: 'btn as-btn', href: `mailto:?subject=${encodeURIComponent(t('recovery_subject'))}&body=${encodeURIComponent(letter)}` }, t('recovery_mail')), closing(done)]);
  me = await api('me');
  if (!first) open('settings', 'devices');
  return false;
}

/** How to get the app onto the home screen; nothing when it was opened from there. */
function installPart() {
  if (installed()) return null;
  const apple = onApple();
  const how = h('p', { className: 'small' }, t(apple ? 'install_ios' : 'install_menu'));
  const button = h('button', { type: 'button', className: 'btn', onclick: run(async () => {
    const offer = installer;
    installer = null; // can only be used once
    offer.prompt();
    if ((await offer.userChoice).outcome === 'accepted') part.hidden = true; else offered();
  }) }, t('install_now'));
  const part = h('div', {}, h('h2', {}, t('install')), h('p', { className: 'soft small' }, t('install_hint')), button, how);
  offered = () => { button.hidden = !installer; how.hidden = Boolean(installer); };
  offered();
  return part;
}

/** On the web each server hands out the pages itself, so using another one is going to its address. In the app it is a
 *  choice, made before there is a group. Most people never need to know, so it is folded away unless one has to be chosen. */
function serverPart() {
  const address = h('input', { type: 'text', inputMode: 'url', autocapitalize: 'none', autocomplete: 'off', spellcheck: false, required: true, placeholder: 'https://' });
  const form = h('form', { onsubmit: run(async (e) => {
    e.preventDefault();
    const at = place.origin(address.value);
    if (!at) throw new Error('bad_address');
    if (at === place.server()) part.open = false;
    else if (!place.inApp) location.href = `${at}/`;
    else {
      if (!await place.answers(at)) throw new Error('no_server');
      place.setServer(at);
      welcome();
    }
  }) }, me && h('p', { className: 'small' }, t('server_move')), h('label', {}, t('server_address'), address), h('button', { className: 'btn' }, t(place.inApp ? 'server_use' : 'server_go')));
  const part = h('details', { className: 'more server', open: !place.server() }, h('summary', {}, t(me ? 'server' : 'server_other')),
    h('p', {}, place.host(), place.server() && h('br'), h('span', { className: 'soft small' }, t('server_hint'))),
    place.inApp && me ? h('p', { className: 'soft small' }, t('server_leave')) : form);
  return part;
}

/** Shown when the server no longer knows this phone. */
function lostPart(mine) {
  const why = h('p');
  const use = h('button', { type: 'button', className: 'btn main', onclick: () => enterInvitation() }, t('have_invitation'));
  const fresh = h('button', { type: 'button', className: 'btn', onclick: () => startGroup() }, t('lost_new'));
  const lost = h('div', {}, why, use, fresh);
  drawing = [() => {
    const reason = store.getStatus().lost;
    lost.hidden = !reason;
    why.textContent = t(reason === 'removed' ? 'lost_removed' : 'lost');
  }];
  redraw = () => { if (mine === view) for (const draw of drawing) draw(); };
  redraw();
  return lost;
}

/** "2 hours ago" */
function ago(at) {
  const seconds = Math.min(0, (at - Date.now()) / 1000);
  const [unit, size] = [['day', 86400], ['hour', 3600], ['minute', 60]].find(([, x]) => -seconds >= x) || ['second', 1];
  return new Intl.RelativeTimeFormat(lang, { numeric: 'auto' }).format(unit === 'second' ? 0 : Math.ceil(seconds / size), unit);
}

/** How far behind this phone is. */
function syncPart() {
  const when = h('dd'); const answered = h('dd');
  const note = h('p', { className: 'small', ariaLive: 'polite' });
  const button = h('button', { type: 'button', className: 'btn main', onclick: run(async () => {
    await store.sync(true);
    const { error } = store.getStatus();
    if (error) throw new Error(error);
  }) });
  const draw = () => {
    const s = store.getStatus();
    when.textContent = s.synced ? ago(s.synced) : t('never_sync');
    when.title = s.synced ? moment(s.synced) : '';
    answered.textContent = num(s.answered);
    button.hidden = s.lost;
    button.textContent = t(s.busy ? 'syncing' : 'sync_now');
    note.textContent = [!s.saved && t('not_saved'), s.waiting > 0 && !s.answered && t('other_unsent'),
      !s.busy && s.error && !s.lost && (['update', 'insecure'].includes(s.error) ? t(`e_${s.error}`) : t('no_contact'))].filter(Boolean).join(' ');
  };
  drawing.push(draw);
  draw();
  return [h('h2', { id: 'sync' }, t('sync')), h('p', { className: 'soft small' }, t('sync_hint')),
    h('dl', { className: 'state' }, h('div', {}, h('dt', {}, t('last_sync')), when), h('div', {}, h('dt', {}, t('since_sync')), answered)), button, note];
}

/** What most people never need. */
function advancedPart() {
  const now = store.getStatus();
  const often = h('select', { onchange: () => {
    store.setOptions({ every: JSON.parse(often.value) });
    hint.hidden = often.value === 'null';
  } }, [1, 5, 15, 60, 1440, null].map((n) => h('option', { value: `${n}`, selected: n === now.every }, t(`every_${n}`))));
  const hint = h('p', { className: 'soft small', hidden: now.every === null }, t('often_hint'));
  return h('details', { className: 'more advanced' }, h('summary', {}, t('advanced')), h('label', {}, t('often'), often), hint,
    store.canTellWifi() ? h('label', { className: 'check' }, h('input', { type: 'checkbox', className: 'switch', role: 'switch', checked: now.wifi, onchange: (e) => store.setOptions({ wifi: e.target.checked }) }), t('only_wifi')) : null);
}

const saveButton = () => h('button', { type: 'button', className: 'btn', onclick: () => place.save(`navnefinder-${new Date().toISOString().slice(0, 10)}.json`, store.backup(), h('a')) }, t('save_group'));
const backupPart = () => [h('h2', {}, t('saving')), h('p', { className: 'soft small' }, t('saving_hint')), saveButton()];

/** What is only about this phone: the design, and what is on the cards. */
function lookPart() {
  const choice = (key) => segmented(globalThis.look.CHOICES[key].map((x) => [x, t(`${key}_${x}`)]), globalThis.look.get(key), (x) => globalThis.look.set(key, x));
  return [h('h2', {}, t('look')), choice('look'), h('p', { className: 'legend' }, t('light')), choice('light'), h('p', { className: 'soft small' }, t('look_hint')),
    h('label', {}, t('surname'), h('input', { type: 'text', maxLength: 40, autocomplete: 'family-name', value: kept.get('surname') ?? '', oninput: (e) => kept.set('surname', e.target.value.trim()) }),
      h('span', { className: 'soft small' }, t('surname_hint'))),
    place.inApp && h('label', { className: 'check' }, h('input', { type: 'checkbox', className: 'switch', role: 'switch', checked: kept.get('buzz') !== 'off', onchange: (e) => { kept.set('buzz', e.target.checked ? 'on' : 'off'); buzz(); } }), t('buzz'))];
}

// ---------- what comes from the others ----------

// The browser's own offer to install the app, where there is one.
let installer = null;
let offered = () => {};
window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); installer = e; offered(); });

/** What the administrator has written to everyone, until it is tapped away on this phone. */
function announce() {
  const bar = document.getElementById('message');
  const notice = me && store.notice();
  if (notice && !nav.hidden) {
    bar.hidden = false;
    bar.replaceChildren(h('p', {}, t(`notice_${notice}`)), h('button', { type: 'button', onclick: () => {
      store.seen();
      announce();
      open('settings', 'devices');
    } }, t('show')));
    return;
  }
  const message = store.message();
  bar.hidden = !message || nav.hidden || kept.get('message') === message.id;
  if (bar.hidden) return;
  const own = message[lang] ? lang : lang === 'da' ? 'en' : 'da';
  bar.replaceChildren(h('p', { lang: own }, message[own]), h('button', { type: 'button', onclick: () => { kept.set('message', message.id); bar.hidden = true; } }, t('message_ok')));
}
store.on('message', announce);

let redraw = () => {};
let drawing = [];
setInterval(() => { if (!document.hidden) redraw(); }, 15000); // "2 minutes ago" must not stand still
store.on('status', () => redraw());
store.on('change', ({ answers, settings, news, joined = [] }) => {
  const now = me && store.me();
  if (!now) return;
  const rules = (m) => JSON.stringify([m.filters, m.gender, m.reveal, m.members.map((x) => x.id), m.years, m.longest, m.owner, m.lost]);
  const people = (m) => JSON.stringify([m.people, m.devices, m.recovery]);
  const shown = people(now) !== people(me);
  const different = news || rules(now) !== rules(me);
  me = now;
  if (joined.length) toast(t('joined_now', { name: joined.join(', ') }), 5000);
  else if (news) toast(t('news', news), 6000);
  else for (const { name, member } of answers) if (member !== me.id && store.matched(name)) toast(t('match', { name }), 4000);
  const no = new Set(answers.filter((a) => a.vote === 'no').map((a) => a.name));
  if (different) {
    generation++;
    filling = null;
    queue = [];
    remaining = null;
    if (tab === 'swipe' && !nav.hidden) swipePage();
  } else queue = queue.filter((c, i) => i === 0 || !no.has(c.name)); // the card on screen stays
  if (document.querySelector('dialog[open]') || nav.hidden || document.activeElement?.tagName === 'SELECT') return;
  if (tab === 'lists' && answers.length) { const at = main.scrollTop; listsPage().then(() => { main.scrollTop = at; }).catch(failed); }
  if (tab === 'filters' && settings && different && me.owner !== me.id) filtersPage();
  if (tab === 'settings' && settings && (different || shown)) { const at = main.scrollTop; settingsPage().then(() => { main.scrollTop = at; }).catch(failed); }
});

// ---------- navigation ----------

const PAGES = { swipe: swipePage, search: searchPage, lists: listsPage, filters: filtersPage, settings: settingsPage };

function open(name, at) {
  tab = name;
  if (name !== 'filters' && name !== 'settings') starting = false;
  redraw = () => {};
  nav.hidden = false;
  document.documentElement.lang = lang; document.title = t('app');
  nav.replaceChildren(...Object.keys(PAGES).map((key) => {
    const button = h('button', { onclick: () => open(key) }, icon(key), t(key));
    if (key === name) button.setAttribute('aria-current', 'page');
    return button;
  }));
  announce();
  return Promise.resolve(PAGES[name](at)).catch((e) => {
    failed(e);
    if (me) show(h('button', { className: 'btn main', onclick: () => open(name) }, t('retry')));
  });
}

async function begin() {
  const link = place.opened();
  const secret = /#invite=/.test(link) ? link : invitation();
  try {
    me = await store.load() || await store.resume() ? await api('me') : null;
    if (store.has() && !me) { // it was closed halfway through joining
      await store.sync(true);
      me = await api('me');
      if (!me) throw new Error('offline');
    }
  } catch (e) {
    if (e.message !== 'offline') failed(e);
    show(logo(), h('p', {}, t('e_offline')), h('button', { className: 'btn main', onclick: begin }, t('retry')));
    return;
  }

  const start = !secret && (link || startLink());
  if (start) {
    try { await fromStartLink(start); return; } catch (e) { failed(e); }
  }
  if (me && !secret) {
    history.replaceState(null, '', '/');
    open('swipe');
    store.sync();
    return;
  }
  if (secret) {
    try { await showInvitation(secret); return; } catch (e) { failed(e); history.replaceState(null, '', '/'); }
  }
  if (me) open('swipe'); else welcome();
}

// Coming back to the app: the lists show times and dates.
document.addEventListener('visibilitychange', () => { if (!document.hidden && me && tab === 'lists' && !nav.hidden) open('lists'); });
window.addEventListener('hashchange', () => { if (invitation() || startLink()) begin(); });

document.documentElement.lang = lang; document.title = t('app');
begin();
/** Android has a link for us, while the app is already open. */
globalThis.navnefinderOpen = () => {
  for (const dialog of document.querySelectorAll('dialog[open]')) dialog.close();
  begin();
};
/** Android's back button. True when there was something here to go back from. */
globalThis.navnefinderBack = () => {
  const dialog = [...document.querySelectorAll('dialog[open]')].at(-1);
  const back = [...main.querySelectorAll('button.link')].find((b) => b.textContent.endsWith(t('back')));
  if (dialog) dialog.close();
  else if (back) back.click();
  else if (me && !nav.hidden && tab !== 'swipe') open('swipe');
  else return false;
  return true;
};
if ('serviceWorker' in navigator && !place.inApp) {
  // A new version waits until the app is closed, or somebody taps here. If it took over by itself, a page that
  // was being opened right then could lose half of its files, and stay blank.
  const worker = navigator.serviceWorker;
  let tapped = false;
  const tell = (found) => {
    if (!found.waiting || !worker.controller) return;
    document.getElementById('update').replaceChildren(t('new_version'), h('button', { type: 'button', onclick: () => {
      tapped = true;
      if (found.waiting) found.waiting.postMessage('go'); else location.reload(); // another tab was first
    } }, t('update_now')));
    document.getElementById('update').hidden = false;
  };
  worker.addEventListener('controllerchange', () => { if (tapped) location.reload(); });
  worker.register('/sw.js').then((found) => {
    tell(found);
    found.addEventListener('updatefound', () => {
      const next = found.installing;
      next.addEventListener('statechange', () => { if (next.state === 'installed') tell(found); });
    });
  }).catch(() => {});
}
