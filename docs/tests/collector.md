# Collector component test inventory

Source collection: [`code/tests/component_tests/Collector/`](../../code/tests/component_tests/Collector/). The table follows the Bruno `info.seq` order. Test IDs and names come from each request definition; the endpoint column shows the HTTP method and path, while the inputs column shows query parameters and body. Bruno variables such as `{player-test-email}` are shown as declared and are resolved by the selected environment or preceding requests. A dash means no request body. These definitions do not prove that a run passed.

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>Collector Test 1</code></small> | Health | <code>GET /health</code> | no body |
| <small><code>Collector - public - Test 1</code></small> | /monster - success | <code>GET /monsters</code> | query <code>playerId={{test-player-Id}}</code>; no body |
| <small><code>Collector - public - Test 1.1</code></small> | /monster - invalid playerId (query param) and body | <code>GET /monsters</code> | query <code>playerId={{test-player-Id-err}}</code>; json <code>{&quot;battleId&quot;:&quot;battle-test-12&quot;}</code> |
| <small><code>Collector - public - Test 1.2</code></small> | /monster - missing playerId | <code>GET /monsters</code> | no body |
| <small><code>Collector - public - Test 2</code></small> | /image - success | <code>GET /monsters/{{monster_id}}/image</code> | no body |
| <small><code>Collector - public - Test 2.1</code></small> | /image - invalid monsterId | <code>GET /monsters/{{monster_id_err}}/image</code> | no body |
| <small><code>Collector - public - Test 2.2</code></small> | /image - missing artwork | <code>GET /monsters/{{monster_id_no_image}}/image</code> | no body |
| <small><code>Collector - public - Test 3</code></small> | /collection - valid playerId | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - public - Test 3.1</code></small> | /collection - invalid playerId | <code>GET /players/{{test-player-Id-err}}/collection</code> | no body |
| <small><code>Collector - public - Test 4</code></small> | /team - success | <code>PUT /players/{{test-player-Id}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;programming-algorithms&quot;,&quot;mathematical-analysis&quot;,&quot;chemistry-of-life&quot;]}</code> |
| <small><code>Collector - public - Test 4.1</code></small> | /team - invalid body | <code>PUT /players/{{test-player-Id}}/team</code> | json <code>{&quot;monsIds&quot;:[&quot;algorithms&quot;,&quot;mathematical-analysis&quot;,&quot;chemistry-of-life&quot;]}</code> |
| <small><code>Collector - public - Test 4.2</code></small> | /team - invalid team composition | <code>PUT /players/{{test-player-Id}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;algorithms&quot;,&quot;algorithms&quot;,&quot;mathematical-analysis&quot;,&quot;chemistry-of-life&quot;]}</code> |
| <small><code>Collector - public - Test 4.3</code></small> | /team - missing card | <code>PUT /players/{{test-player-Id}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;algorithms&quot;,&quot;mathematical-analysis&quot;,&quot;chemistry-of-life&quot;]}</code> |
| <small><code>Collector - public - Test 4.4</code></small> | /team - card not in collection | <code>PUT /players/{{test-player-Id}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;human-anatomy-i&quot;,&quot;mathematical-analysis&quot;,&quot;chemistry-of-life&quot;]}</code> |
| <small><code>Collector - internal - Test 1</code></small> | /initialize - success | <code>POST /internal/players/{{test-player-Id-new}}/collection/initialize</code> | no body |
| <small><code>Collector - internal - Test 1.1</code></small> | /initialize - user already exists | <code>POST /internal/players/{{test-player-Id}}/collection/initialize</code> | no body |
| <small><code>Collectore - internal - Test 2</code></small> | /monsters - success | <code>POST /internal/players/{{test-player-Id}}/collection/monsters</code> | json <code>{&quot;monsterId&quot;:&quot;{{monster_id}}&quot;}</code> |
| <small><code>Collectore - internal - Test 2.1</code></small> | /monsters - error monsterId | <code>POST /internal/players/{{test-player-Id}}/collection/monsters</code> | json <code>{&quot;monsterId&quot;:&quot;{{monster_id_err}}&quot;}</code> |
| <small><code>Collectore - internal - Test 2.2</code></small> | /monsters - error body | <code>POST /internal/players/{{test-player-Id}}/collection/monsters</code> | json <code>{&quot;monstertest&quot;:&quot;{{monster_id}}&quot;}</code> |
| <small><code>Collectore - internal - Test 2.3</code></small> | /monsters - invalid playerId | <code>POST /internal/players/{{test-player-Id-err}}/collection/monsters</code> | json <code>{&quot;monsterId&quot;:&quot;{{monster_id}}&quot;}</code> |
| <small><code>Collectore - internal - Test 3</code></small> | /team - success | <code>GET /internal/players/{{test-player-Id}}/team</code> | json <code>{&quot;monsterIds&quot;:[&quot;test&quot;]}</code> |
| <small><code>Collectore - internal - Test 4</code></small> | /collection - success | <code>DELETE /internal/players/{{test-player-Id-new}}/collection</code> | no body |
| <small><code>Collectore - internal - Test 4.1</code></small> | /collection - invalid playerId | <code>DELETE /internal/players/{{test-player-Id-err}}/collection</code> | json <code>{&quot;monsterIds&quot;:[&quot;test&quot;]}</code> |
| <small><code>Collector - Test 24</code></small> | Access security - missing service credentials | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Test 25</code></small> | Access security - missing JWT | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Test 26</code></small> | Access security - inactive JWT | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Test 27</code></small> | Access security - wrong owner | <code>GET /players/test-player-secondary/collection</code> | no body |
| <small><code>Collector - Test 28</code></small> | Access security - wrong role | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Test 29</code></small> | Access security - Authenticator unavailable | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Test 30</code></small> | Access security - valid JWT reaches application | <code>GET /players/{{test-player-Id}}/collection</code> | no body |
| <small><code>Collector - Hardening 1</code></small> | Reject NaN JSON number | <code>PUT /players/{{test-player-Id}}/team</code> | text <code>{&quot;monsterIds&quot;:[&quot;missing-one&quot;,&quot;missing-two&quot;,&quot;missing-three&quot;],&quot;probe&quot;:NaN}</code> |
| <small><code>Collector - Hardening 2</code></small> | Reject infinite JSON number | <code>PUT /players/{{test-player-Id}}/team</code> | text <code>{&quot;monsterIds&quot;:[&quot;missing-one&quot;,&quot;missing-two&quot;,&quot;missing-three&quot;],&quot;probe&quot;:1e999}</code> |
| <small><code>Collector - Hardening 3</code></small> | Reject overlong JSON string | <code>PUT /players/{{test-player-Id}}/team</code> | text <code>{&quot;monsterIds&quot;:[&quot;{{hardeningLongText}}&quot;,&quot;missing-two&quot;,&quot;missing-three&quot;]}</code> |
| <small><code>Collector - Hardening 4</code></small> | Reject control character in JSON string | <code>PUT /players/{{test-player-Id}}/team</code> | text <code>{&quot;monsterIds&quot;:[&quot;bad\u0000id&quot;,&quot;missing-two&quot;,&quot;missing-three&quot;]}</code> |

Cross-check: the attached Collector document includes collection initialization, team validation, image errors, and deletion. The current component collection has initialization and team/image cases but no dedicated collection-deletion request. Test numbers 5–23 are absent from the current request IDs; confirm or add any still-intended cases.
