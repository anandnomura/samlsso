<?php

$config = [
    'admin' => [
        'core:AdminPassword',
    ],
    'example-userpass' => [
        'exampleauth:UserPass',
        'alice:password' => [
            'uid' => ['alice'],
            'email' => ['alice@example.com'],
            'displayName' => ['Alice Example'],
            'persona' => ['Developer'],
            'title' => ['Senior Developer'],
            'department' => ['Platform Engineering'],
            'location' => ['Austin, TX'],
            'employeeType' => ['Individual Contributor'],
            'manager' => ['Priya Shah'],
            'groups' => ['engineering', 'finance'],
            'roles' => ['admin'],
        ],
        'alicemanager:password' => [
            'uid' => ['alicemanager'],
            'email' => ['alicemanager@example.com'],
            'displayName' => ['Alice Manager'],
            'persona' => ['Manager'],
            'title' => ['Engineering Manager'],
            'department' => ['Platform Engineering'],
            'location' => ['Chicago, IL'],
            'employeeType' => ['People Manager'],
            'manager' => ['Jordan Lee'],
            'groups' => ['engineering', 'leadership'],
            'roles' => ['manager'],
        ],
    ],
];
