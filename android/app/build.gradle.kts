plugins { id("com.android.application") }

// -PdefaultServer=https://… fills in a server at the first start. Without it one is asked for.
val defaultServer = providers.gradleProperty("defaultServer").getOrElse("")
// The key for test versions is kept outside the repository.
val testKey = providers.environmentVariable("TEST_KEYSTORE").orNull

android {
    namespace = "io.github.tueboesen.navnefinder"
    compileSdk = 36
    defaultConfig {
        applicationId = "io.github.tueboesen.navnefinder"
        minSdk = 26
        targetSdk = 36
        versionCode = 6
        versionName = "1.0"
        // links to this server open in the app, if the server knows the app: web/assetlinks.json
        manifestPlaceholders["host"] = defaultServer.substringAfter("://").substringBefore("/").substringBefore(":").ifEmpty { "no-server.invalid" }
        buildConfigField("String", "DEFAULT_SERVER", "\"$defaultServer\"")
    }
    buildFeatures { buildConfig = true; resValues = true }
    signingConfigs {
        if (testKey != null) create("test") {
            storeFile = file(testKey)
            storePassword = System.getenv("TEST_PASSWORD")
            keyAlias = "test"
            keyPassword = System.getenv("TEST_PASSWORD")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            vcsInfo { include = false } // the git version would make builds differ: docs/verify.md
        }
        create("tryout") { // installs beside the real one
            initWith(getByName("release"))
            applicationIdSuffix = ".tryout"
            versionNameSuffix = "-tryout"
            resValue("string", "app_name", "Navnefinder test")
            signingConfig = signingConfigs.findByName("test")
        }
    }
    dependenciesInfo { includeInApk = false; includeInBundle = false }
    lint { abortOnError = true }
}

/** The pages and the names, the same as the server hands out. */
abstract class Pack : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE) abstract val from: ConfigurableFileCollection
    @get:Internal abstract val script: RegularFileProperty
    @get:OutputDirectory abstract val out: DirectoryProperty
    @get:Inject abstract val exec: ExecOperations
    @TaskAction fun pack() {
        exec.exec { commandLine("python3", "-B", script.get().asFile.path, out.get().dir("web").asFile.path) }
    }
}
val pack = tasks.register<Pack>("packWeb") {
    val top = rootDir.parentFile
    from.from(top.resolve("web"), top.resolve("data"), top.resolve("server.py"), top.resolve("tools/pack.py"))
    script = top.resolve("tools/pack.py")
}
androidComponents.onVariants { it.sources.assets?.addGeneratedSourceDirectory(pack, Pack::out) }
