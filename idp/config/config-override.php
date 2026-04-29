<?php

$config = array_replace($config, [
    'technicalcontact_name' => 'SSO Demo',
    'technicalcontact_email' => 'demo@example.com',
    'timezone' => 'America/Chicago',
    'secretsalt' => 'local-demo-secret-salt',
    'cachedir' => '/tmp/simplesaml-cache',
    'tempdir' => '/tmp/simplesaml-temp',
    'module.enable' => array_replace($config['module.enable'] ?? [], [
        'admin' => true,
        'exampleauth' => true,
    ]),
    'enable.saml20-idp' => true,
]);
