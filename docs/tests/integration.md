# Integration test inventory

Source collection: [`code/tests/integration_tests/Integration/`](../../code/tests/integration_tests/Integration/). This end-to-end collection exercises services through the Gateway, including Gateway-only checks. Run the phase folders in the listed order because later requests use runtime values established earlier. Each phase table follows its Bruno `info.seq`; the test ID/name, endpoint (HTTP method and path), query parameters, and body are read from the request definitions. Bruno variables (for example `{{activePlayerId}}`) are shown as declared and resolved by the selected environment or preceding requests. A dash means no request body. This inventory does not imply a successful run.

## 00 — Gateway check

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — API Gateway - Integration</code></small> | GET health | <code>GET /health</code> | no body |
| <small><code>02 — API Gateway - Integration</code></small> | GET unknown route | <code>GET /route-che-non-esiste</code> | no body |
| <small><code>03 — Authenticator - Integration</code></small> | Logout without JWT is rejected | <code>POST /auth/logout</code> | no body |
| <small><code>04 — API Gateway - Integration</code></small> | Protected route rejects missing JWT | <code>GET /tutorial</code> | no body |
| <small><code>05 — API Gateway - Integration</code></small> | Protected route rejects invalid JWT | <code>GET /tutorial</code> | no body |
| <small><code>06 — API Gateway - Integration</code></small> | Hardening rejects too many query parameters | <code>GET /health</code> | query <code>p01=1&amp;p02=1&amp;p03=1&amp;p04=1&amp;p05=1&amp;p06=1&amp;p07=1&amp;p08=1&amp;p09=1&amp;p10=1&amp;p11=1&amp;p12=1&amp;p13=1&amp;p14=1&amp;p15=1&amp;p16=1&amp;p17=1&amp;p18=1&amp;p19=1&amp;p20=1&amp;p21=1&amp;p22=1&amp;p23=1&amp;p24=1&amp;p25=1&amp;p26=1&amp;p27=1&amp;p28=1&amp;p29=1&amp;p30=1&amp;p31=1&amp;p32=1&amp;p33=1&amp;p34=1&amp;p35=1&amp;p36=1&amp;p37=1&amp;p38=1&amp;p39=1&amp;p40=1&amp;p41=1&amp;p42=1&amp;p43=1&amp;p44=1&amp;p45=1&amp;p46=1&amp;p47=1&amp;p48=1&amp;p49=1&amp;p50=1&amp;p51=1&amp;p52=1&amp;p53=1&amp;p54=1&amp;p55=1&amp;p56=1&amp;p57=1&amp;p58=1&amp;p59=1&amp;p60=1&amp;p61=1&amp;p62=1&amp;p63=1&amp;p64=1&amp;p65=1</code>; no body |

## 01 — Login validation

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Authenticator - Test 5</code></small> | Login - invalid JSON object | <code>POST /auth/login</code> | json <code>[]</code> |
| <small><code>02 — Authenticator - Test 3</code></small> | Login - wrong password | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;WrongPassword123!&quot;}</code> |

## 02 — Player creation and authentication

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Player Manager - Test 17</code></small> | Register - success and default profile | <code>POST /players</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;,&quot;nickname&quot;:&quot;{{player-test-nickname}}&quot;}</code> |
| <small><code>02 — Authenticator - Integration</code></small> | Login - newly created account | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>03 — Authenticator - Test 14</code></small> | Reserve - existing email rejected | <code>POST /players</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;,&quot;nickname&quot;:&quot;{{player-test-nickname-diff}}&quot;}</code> |
| <small><code>04 — Player Manager - Test 13</code></small> | Register - duplicate nickname | <code>POST /players</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email-2}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;,&quot;nickname&quot;:&quot;{{player-test-nickname}}&quot;}</code> |
| <small><code>05 — Authenticator - Test 2</code></small> | Login - correct credentials | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>06 — Player Manager - Test 2</code></small> | Get player - own profile | <code>GET /players/{{activePlayerId}}</code> | no body |
| <small><code>07 — Player Manager - Test 5</code></small> | Update profile - success | <code>PUT /players/{{activePlayerId}}</code> | json <code>{&quot;nickname&quot;:&quot;Updated_{{player-test-nickname}}&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Profile changed by Bruno&quot;}</code> |
| <small><code>08 — Player Manager - Test 8</code></small> | Get player - update persisted | <code>GET /players/{{activePlayerId}}</code> | no body |
| <small><code>09 — Player Manager - Integration</code></small> | Register conflict-nickname helper account | <code>POST /players</code> | json <code>{&quot;email&quot;:&quot;{{conflict-player-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;,&quot;nickname&quot;:&quot;{{conflict-player-nickname}}&quot;}</code> |
| <small><code>10 — Player Manager - Test 9</code></small> | Update profile - nickname already taken | <code>PUT /players/{{activePlayerId}}</code> | json <code>{&quot;nickname&quot;:&quot;{{conflict-player-nickname}}&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Conflict case&quot;}</code> |
| <small><code>11 — Authenticator - Test 50</code></small> | Token - JSON password grant | <code>POST /token</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>12 — Authenticator - Test 7</code></small> | Logout - revoke server session | <code>POST /auth/logout</code> | no body |
| <small><code>13 — Authenticator - Integration</code></small> | Revoked JWT cannot access profile | <code>GET /players/{{activePlayerId}}</code> | no body |

## 03 — Catalog and player state

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Collector - public - Test 1</code></small> | GET monster catalog - success | <code>GET /monsters</code> | query <code>playerId={{activePlayerId}}</code>; no body |
| <small><code>02 — Collector - public - Test 1.2</code></small> | GET monster catalog - missing playerId | <code>GET /monsters</code> | no body |
| <small><code>03 — Collector - Integration</code></small> | GET monster catalog denies other owner | <code>GET /monsters</code> | query <code>playerId={{test-player-Id-err}}</code>; json <code>{&quot;battleId&quot;:&quot;battle-test-12&quot;}</code> |
| <small><code>04 — Collector - public - Test 2</code></small> | GET card image - success | <code>GET /monsters/{{monster_id}}/image</code> | no body |
| <small><code>05 — Collector - public - Test 2.1</code></small> | GET card image - invalid monsterId | <code>GET /monsters/{{monster_id_err}}/image</code> | no body |
| <small><code>06 — Player Manager - Test 4</code></small> | GET tutorial - expected guide | <code>GET /tutorial</code> | no body |
| <small><code>07 — Player Manager - Integration</code></small> | GET profile - deny unknown owner | <code>GET /players/{{test-player-Id-err}}</code> | no body |
| <small><code>08 — Collector - Integration</code></small> | Registration initializes the starter collection | <code>GET /players/{{activePlayerId}}/collection</code> | no body |
| <small><code>09 — Collector - public - Test 3</code></small> | GET collection - active player | <code>GET /players/{{activePlayerId}}/collection</code> | no body |
| <small><code>10 — Collector - Integration</code></small> | GET collection - deny other owner | <code>GET /players/{{test-player-Id-err}}/collection</code> | no body |
| <small><code>11 — Collector - public - Test 4</code></small> | PUT team - owned starter cards | <code>PUT /players/{{activePlayerId}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;{{starterMonsterId1}}&quot;,&quot;{{starterMonsterId2}}&quot;,&quot;{{starterMonsterId3}}&quot;]}</code> |
| <small><code>12 — Collector - public - Test 4.4</code></small> | PUT team - card not owned | <code>PUT /players/{{activePlayerId}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;{{starterMonsterId1}}&quot;,&quot;{{starterMonsterId2}}&quot;,&quot;{{monster_id_not_owned}}&quot;]}</code> |
| <small><code>13 — Encounter - Integration</code></small> | GET encounters denies other owner | <code>GET /players/{{test-player-Id-err}}/encounters</code> | no body |

## 04 — Battle

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Game Manager - Test 2</code></small> | POST battles - missing playerId | <code>POST /battles</code> | json <code>{}</code> |
| <small><code>02 — Game Manager - Test 3</code></small> | POST battles - invalid playerId type | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:123}</code> |
| <small><code>03 — Game Manager - Test 43</code></small> | POST battles - empty playerId | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:&quot;&quot;}</code> |
| <small><code>04 — Game Manager - Test 9</code></small> | POST battles - create active battle | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>05 — Game Manager - Test 10</code></small> | POST battles - resume active battle | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>06 — Game Manager - Test 11</code></small> | POST actions - missing battle | <code>POST /battles/no-such-battle/actions</code> | json <code>{&quot;actionType&quot;:&quot;abandon&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>07 — Game Manager - Test 12</code></small> | POST actions - invalid action | <code>POST /battles/no-such-battle/actions</code> | json <code>{&quot;actionType&quot;:&quot;dance&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>08 — Game Manager - Test 13</code></small> | POST battles - active battle for action tests | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>09 — Player Manager - Integration</code></small> | Register second battle player | <code>POST /players</code> | json <code>{&quot;email&quot;:&quot;{{battle-helper-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;,&quot;nickname&quot;:&quot;{{battle-helper-nickname}}&quot;}</code> |
| <small><code>10 — Game Manager - Test 14</code></small> | POST actions - wrong owner | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;abandon&quot;,&quot;playerId&quot;:&quot;{{battleOtherPlayerId}}&quot;}</code> |
| <small><code>11 — Game Manager - Test 15</code></small> | POST actions - missing playerId | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;abandon&quot;}</code> |
| <small><code>12 — Game Manager - Test 16</code></small> | POST actions - attack missing moveId | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;attack&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>13 — Game Manager - Test 17</code></small> | POST actions - attacker not in team | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;attack&quot;,&quot;moveId&quot;:&quot;not-in-the-team&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>14 — Game Manager - Test 44</code></small> | POST actions - empty moveId | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;attack&quot;,&quot;moveId&quot;:&quot;&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>15 — Game Manager - Test 18</code></small> | POST actions - abandon battle | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;abandon&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>16 — Game Manager - Integration</code></small> | POST actions - abandoned battle is no longer active | <code>POST /battles/{{gmResumeBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;abandon&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>17 — Game Manager - Test 20</code></small> | POST battles - deterministic victory setup | <code>POST /battles</code> | json <code>{&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>18 — Game Manager - Test 21</code></small> | POST actions - win and persist reward | <code>POST /battles/{{gmWinBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;attack&quot;,&quot;moveId&quot;:&quot;{{starterMonsterId1}}&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |
| <small><code>19 — Game Manager - Integration</code></small> | POST actions - completed victory is not active | <code>POST /battles/{{gmWinBattleId}}/actions</code> | json <code>{&quot;actionType&quot;:&quot;attack&quot;,&quot;moveId&quot;:&quot;{{starterMonsterId1}}&quot;,&quot;playerId&quot;:&quot;{{activePlayerId}}&quot;}</code> |

## 05 — Cross-service verification

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Collector - public - Test 3</code></small> | GET collection - boss reward | <code>GET /players/{{activePlayerId}}/collection</code> | no body |
| <small><code>02 — Collector - public - Test 1</code></small> | GET monster catalog - boss owned | <code>GET /monsters</code> | query <code>playerId={{activePlayerId}}</code>; no body |
| <small><code>03 — Encounter - Test 16</code></small> | GET encounters - winning battle saved and ordered | <code>GET /players/{{activePlayerId}}/encounters</code> | no body |
| <small><code>04 — Encounter - Integration</code></small> | Verify victory reward and encounter consistency | <code>GET /players/{{activePlayerId}}/encounters</code> | no body |

## 06 — Cleanup

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>01 — Authenticator - Integration</code></small> | Login before deleting active player | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>02 — Player Manager - Integration</code></small> | Delete active integration player | <code>DELETE /players/{{activePlayerId}}</code> | no body |
| <small><code>03 — Authenticator - Integration</code></small> | Deleted account cannot log in | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>04 — Authenticator - Integration</code></small> | Deleted player JWT is revoked | <code>GET /players/{{activePlayerId}}</code> | no body |
| <small><code>05 — Collector - Integration</code></small> | Verify deleted player token is revoked | <code>GET /players/{{activePlayerId}}/collection</code> | no body |
| <small><code>06 — Encounter - Integration</code></small> | Verify deleted player token is revoked | <code>GET /players/{{activePlayerId}}/encounters</code> | no body |
| <small><code>07 — Authenticator - Integration</code></small> | Login before deleting conflict helper | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{conflict-player-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>08 — Player Manager - Integration</code></small> | Delete conflict-nickname helper account | <code>DELETE /players/{{conflictPlayerId}}</code> | no body |
| <small><code>09 — Authenticator - Integration</code></small> | Conflict helper account cannot log in | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{conflict-player-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>10 — Authenticator - Integration</code></small> | Login before deleting battle helper | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{battle-helper-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>11 — Player Manager - Integration</code></small> | Delete second battle player | <code>DELETE /players/{{battleOtherPlayerId}}</code> | no body |
| <small><code>12 — Authenticator - Integration</code></small> | Battle helper account cannot log in | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{battle-helper-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>13 — Authenticator - Integration</code></small> | Login before deleting duplicate nickname account | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email-2}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>14 — Player Manager - Integration</code></small> | Delete unexpected duplicate-nickname registration | <code>DELETE /players/{{duplicateNicknamePlayerId}}</code> | no body |
| <small><code>15 — Authenticator - Integration</code></small> | Duplicate-nickname account cannot log in | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email-2}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |

Cross-check: the supplied integration document reports 71 requests and 215 declared runtime assertions across the seven phases. The repository contains 72 request files in those phases (folder metadata excluded). Reconcile the one-request difference and assertion count against Bruno before relying on the PDF figures as current.
