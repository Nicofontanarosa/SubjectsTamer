# Player Manager component test inventory

Source collection: [`code/tests/component_tests/Player Manager/`](../../code/tests/component_tests/Player%20Manager/). The table follows the Bruno `info.seq` order. Test IDs and names come from each request definition; the endpoint column shows the HTTP method and path, while the inputs column shows query parameters and body. Bruno variables such as `{player-test-email}` are shown as declared and are resolved by the selected environment or preceding requests. A dash means no request body. These definitions do not prove that a run passed.

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>Player Manager - Test 1</code></small> | Health - success | <code>GET /health</code> | no body |
| <small><code>Player Manager - Test 2</code></small> | Get player - seeded profile | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 3</code></small> | Get player - unknown ID | <code>GET /players/{{test-player-Id-err}}</code> | no body |
| <small><code>Player Manager - Test 4</code></small> | Tutorial - expected guide | <code>GET /tutorial</code> | no body |
| <small><code>Player Manager - Test 5</code></small> | Update profile - success | <code>PUT /players/{{test-player-Id}}</code> | json <code>{&quot;nickname&quot;:&quot;UpdatedPlayer&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Profile changed by Bruno&quot;}</code> |
| <small><code>Player Manager - Test 6</code></small> | Update profile - whitespace-only nickname | <code>PUT /players/{{test-player-Id}}</code> | json <code>{&quot;nickname&quot;:&quot;   &quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Should not be saved&quot;}</code> |
| <small><code>Player Manager - Test 7</code></small> | Update profile - biography over 500 characters | <code>PUT /players/{{test-player-Id}}</code> | json <code>{&quot;nickname&quot;:&quot;UpdatedPlayer&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA&quot;}</code> |
| <small><code>Player Manager - Test 8</code></small> | Get player - update persisted | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 9</code></small> | Update profile - nickname already taken | <code>PUT /players/{{test-player-Id}}</code> | json <code>{&quot;nickname&quot;:&quot;ExistingPlayer&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Conflict case&quot;}</code> |
| <small><code>Player Manager - Test 10</code></small> | Update profile - missing required bio | <code>PUT /players/{{test-player-Id}}</code> | json <code>{&quot;nickname&quot;:&quot;TempPlayer&quot;,&quot;avatar&quot;:&quot;mage&quot;}</code> |
| <small><code>Player Manager - Test 11</code></small> | Update profile - unknown player | <code>PUT /players/{{test-player-Id-err}}</code> | json <code>{&quot;nickname&quot;:&quot;OtherPlayer&quot;,&quot;avatar&quot;:&quot;ranger&quot;,&quot;bio&quot;:&quot;&quot;}</code> |
| <small><code>Player Manager - Test 12</code></small> | Register - invalid nickname | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-invalid&quot;,&quot;nickname&quot;:&quot;  &quot;}</code> |
| <small><code>Player Manager - Test 13</code></small> | Register - duplicate nickname | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-conflict&quot;,&quot;nickname&quot;:&quot;ExistingPlayer&quot;}</code> |
| <small><code>Player Manager - Test 14</code></small> | Register - missing JSON object | <code>POST /internal/registration</code> | json <code>[]</code> |
| <small><code>Player Manager - Test 15</code></small> | Register - unknown identity | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-unknown-identity&quot;,&quot;nickname&quot;:&quot;UnknownPlayer&quot;}</code> |
| <small><code>Player Manager - Test 16</code></small> | Stub - reset before registration | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 17</code></small> | Register - success and default profile | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-success&quot;,&quot;nickname&quot;:&quot;RegisteredPlayer&quot;}</code> |
| <small><code>Player Manager - Test 18</code></small> | Stub - collection and account activation confirmed | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 19</code></small> | Stub - reset before idempotent retry | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 20</code></small> | Register - retry with different profile preserves original | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-success&quot;,&quot;nickname&quot;:&quot;DifferentRetry&quot;}</code> |
| <small><code>Player Manager - Test 21</code></small> | Stub - completed registration not repeated | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 22</code></small> | Stub - reset before Collector failure | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 23</code></small> | Stub - simulate Collector 503 | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;initialize&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 24</code></small> | Register - Collector failure | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-failure&quot;,&quot;nickname&quot;:&quot;RetryPlayer&quot;}</code> |
| <small><code>Player Manager - Test 25</code></small> | Stub - identity stays pending | <code>GET /internal/credentials/test-registration-failure</code> | no body |
| <small><code>Player Manager - Test 26</code></small> | Stub - failure never activates account | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 27</code></small> | Stub - restore idempotent Collector response | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;initialize&quot;,&quot;status&quot;:200}</code> |
| <small><code>Player Manager - Test 28</code></small> | Register - retry reuses original profile | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-failure&quot;,&quot;nickname&quot;:&quot;IgnoredRetry&quot;}</code> |
| <small><code>Player Manager - Test 29</code></small> | Stub - retried identity active | <code>GET /internal/credentials/test-registration-failure</code> | no body |
| <small><code>Player Manager - Test 30</code></small> | Stub - reset before activation failure | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 31</code></small> | Stub - simulate Authenticator failure | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;activate&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 32</code></small> | Register - activation failure | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-activation&quot;,&quot;nickname&quot;:&quot;ActivationPlayer&quot;}</code> |
| <small><code>Player Manager - Test 33</code></small> | Stub - failed activation preserves pending state | <code>GET /internal/credentials/test-registration-activation</code> | no body |
| <small><code>Player Manager - Test 34</code></small> | Stub - restore activation | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;activate&quot;,&quot;status&quot;:204}</code> |
| <small><code>Player Manager - Test 35</code></small> | Register - retry failed activation | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-activation&quot;,&quot;nickname&quot;:&quot;ActivationPlayer&quot;}</code> |
| <small><code>Player Manager - Test 36</code></small> | Stub - reset before successful deletion | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 37</code></small> | Delete player - success with all dependencies | <code>DELETE /internal/players/{{player-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 38</code></small> | Get player - deleted account not found | <code>GET /players/{{player-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 39</code></small> | Stub - all dependencies cleaned before identity removal | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 40</code></small> | Stub - reset before failed deletion | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 41</code></small> | Stub - simulate Encounter 503 | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;encounter_delete&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 42</code></small> | Delete player - dependency failed | <code>DELETE /internal/players/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 43</code></small> | Get player - failed deletion preserves profile | <code>GET /players/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 44</code></small> | Stub - failed deletion preserves deleting identity | <code>GET /internal/credentials/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 45</code></small> | Stub - failed cleanup still called all services | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 46</code></small> | Stub - reset before retry | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 47</code></small> | Stub - Collector already empty | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;collector_delete&quot;,&quot;status&quot;:404}</code> |
| <small><code>Player Manager - Test 48</code></small> | Delete player - successful retry | <code>DELETE /internal/players/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 49</code></small> | Get player - retry removed profile | <code>GET /players/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 50</code></small> | Stub - retry called all three dependencies | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 51</code></small> | Stub - reset before repeated deletion | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 52</code></small> | Delete player - already absent | <code>DELETE /internal/players/{{player-failed-delete-id}}</code> | no body |
| <small><code>Player Manager - Test 53</code></small> | Stub - repeated deletion still cleans all services | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 54</code></small> | Stub - reset before identity removal failure | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 55</code></small> | Stub - simulate identity removal failure | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;remove_identity&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 56</code></small> | Delete player - identity removal failure | <code>DELETE /internal/players/test-registration-success</code> | no body |
| <small><code>Player Manager - Test 57</code></small> | Get player - profile already removed | <code>GET /players/test-registration-success</code> | no body |
| <small><code>Player Manager - Test 58</code></small> | Stub - identity remains deleting | <code>GET /internal/credentials/test-registration-success</code> | no body |
| <small><code>Player Manager - Test 59</code></small> | Stub - restore identity removal | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;remove_identity&quot;,&quot;status&quot;:204}</code> |
| <small><code>Player Manager - Test 60</code></small> | Delete player - retry after profile removed | <code>DELETE /internal/players/test-registration-success</code> | no body |
| <small><code>Player Manager - Test 61</code></small> | Protected profile - missing JWT | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 62</code></small> | Protected profile - invalid JWT | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 63</code></small> | Protected profile - valid JWT | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 64</code></small> | Protected profile - other owner denied | <code>GET /players/{{player-second-id}}</code> | no body |
| <small><code>Player Manager - Test 65</code></small> | Protected profile - wrong role denied | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 66</code></small> | Stub - simulate unavailable introspection | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;introspect&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 67</code></small> | Protected profile - Authenticator unavailable | <code>GET /players/{{test-player-Id}}</code> | no body |
| <small><code>Player Manager - Test 68</code></small> | Stub - restore introspection | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 69</code></small> | Stub - simulate rollback cleanup failure | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;encounter_delete&quot;,&quot;status&quot;:503}</code> |
| <small><code>Player Manager - Test 70</code></small> | Register - definitive rejection with failed rollback | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-rollback&quot;,&quot;nickname&quot;:&quot; &quot;}</code> |
| <small><code>Player Manager - Test 71</code></small> | Stub - rolling back persists | <code>GET /internal/credentials/test-registration-rollback</code> | no body |
| <small><code>Player Manager - Test 72</code></small> | Stub - restore rollback cleanup | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;encounter_delete&quot;,&quot;status&quot;:204}</code> |
| <small><code>Player Manager - Test 73</code></small> | Register - retry completes rollback | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-rollback&quot;,&quot;nickname&quot;:&quot;Valid&quot;}</code> |
| <small><code>Player Manager - Test 74</code></small> | Stub - rolled back identity absent | <code>GET /internal/credentials/test-registration-rollback</code> | no body |
| <small><code>Player Manager - Test 75</code></small> | Stub - reset before unknown identity deletion | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 76</code></small> | Delete player - unknown identity is idempotent | <code>DELETE /internal/players/{{test-player-Id-err}}</code> | no body |
| <small><code>Player Manager - Test 77</code></small> | Stub - unknown identity still cleans all services | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 78</code></small> | Protected tutorial - missing JWT | <code>GET /tutorial</code> | no body |
| <small><code>Player Manager - Test 79</code></small> | Protected update - other owner denied | <code>PUT /players/{{player-second-id}}</code> | json <code>{&quot;nickname&quot;:&quot;UnauthorizedUpdate&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;Unauthorized profile change&quot;}</code> |
| <small><code>Player Manager - Test 80</code></small> | Protected deletion - other owner denied | <code>DELETE /internal/players/{{player-second-id}}</code> | no body |
| <small><code>Player Manager - Test 81</code></small> | Delete player - invalid ID | <code>DELETE /internal/players/invalid.player</code> | no body |
| <small><code>Player Manager - Hardening 1</code></small> | Reject NaN JSON number | <code>PUT /players/{{test-player-Id}}</code> | text <code>{&quot;nickname&quot;:NaN,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;test&quot;}</code> |
| <small><code>Player Manager - Hardening 2</code></small> | Reject infinite JSON number | <code>PUT /players/{{test-player-Id}}</code> | text <code>{&quot;nickname&quot;:1e999,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;test&quot;}</code> |
| <small><code>Player Manager - Hardening 3</code></small> | Reject overlong JSON string | <code>PUT /players/{{test-player-Id}}</code> | text <code>{&quot;nickname&quot;:&quot;Test&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;{{hardeningLongText}}&quot;}</code> |
| <small><code>Player Manager - Hardening 4</code></small> | Reject control character in JSON string | <code>PUT /players/{{test-player-Id}}</code> | text <code>{&quot;nickname&quot;:&quot;Test&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;a\u0000b&quot;}</code> |
| <small><code>Player Manager - Hardening 5</code></small> | Keep code-like bio text literal | <code>PUT /players/{{test-player-Id}}</code> | text <code>{&quot;nickname&quot;:&quot;HardeningText&quot;,&quot;avatar&quot;:&quot;mage&quot;,&quot;bio&quot;:&quot;__import__(&#x27;os&#x27;).system(&#x27;id&#x27;)&quot;}</code> |
| <small><code>Player Manager - Test 87</code></small> | Stub - reset before registration timeout | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 88</code></small> | Stub - configure initialize timeout | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;initialize&quot;,&quot;status&quot;:201,&quot;delaySeconds&quot;:6}</code> |
| <small><code>Player Manager - Test 89</code></small> | Register - Collector timeout | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-timeout&quot;,&quot;nickname&quot;:&quot;TimeoutPlayer&quot;}</code> |
| <small><code>Player Manager - Test 90</code></small> | Stub - registration timeout preserves pending identity | <code>GET /internal/credentials/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 91</code></small> | Get player - registration timeout preserves profile | <code>GET /players/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 92</code></small> | Stub - registration timeout never activates identity | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 93</code></small> | Stub - configure initialize normal response | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;initialize&quot;,&quot;status&quot;:201,&quot;delaySeconds&quot;:0}</code> |
| <small><code>Player Manager - Test 94</code></small> | Register - retry after Collector timeout | <code>POST /internal/registration</code> | json <code>{&quot;playerId&quot;:&quot;test-registration-timeout&quot;,&quot;nickname&quot;:&quot;IgnoredTimeoutRetry&quot;}</code> |
| <small><code>Player Manager - Test 95</code></small> | Stub - registration retry activates identity | <code>GET /internal/credentials/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 96</code></small> | Stub - retry initializes then activates | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 97</code></small> | Stub - reset before deletion timeout | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 98</code></small> | Stub - configure encounter_delete timeout | <code>POST /__configure</code> | json <code>{&quot;operation&quot;:&quot;encounter_delete&quot;,&quot;status&quot;:204,&quot;delaySeconds&quot;:6}</code> |
| <small><code>Player Manager - Test 99</code></small> | Delete player - Encounter timeout | <code>DELETE /internal/players/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 100</code></small> | Get player - deletion timeout preserves profile | <code>GET /players/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 101</code></small> | Stub - deletion timeout preserves deleting identity | <code>GET /internal/credentials/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 102</code></small> | Stub - deletion timeout still attempts all cleanup | <code>GET /__calls</code> | no body |
| <small><code>Player Manager - Test 103</code></small> | Stub - clear timeout before deletion retry | <code>POST /__reset</code> | no body |
| <small><code>Player Manager - Test 104</code></small> | Delete player - retry after Encounter timeout | <code>DELETE /internal/players/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 105</code></small> | Get player - timeout retry removed profile | <code>GET /players/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 106</code></small> | Stub - timeout retry removed identity | <code>GET /internal/credentials/test-registration-timeout</code> | no body |
| <small><code>Player Manager - Test 107</code></small> | Stub - retry removes identity after all cleanup | <code>GET /__calls</code> | no body |
