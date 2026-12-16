// No Shell dependencies. All times here are monotonic milliseconds.
export const POSES = Object.freeze({
    focus: 'Laptop', curious: 'Curious', welcome: 'Welcome', sleep: 'Sleep',
    think: 'Think', pout: 'Pout', celebrate: 'Celebrate', walk: 'Walk',
});
export const PRIORITY = {walk: 1, reaction: 2, mark: 3, manual: 4};

function check(name) {
    if (!Object.hasOwn(POSES, name))
        throw new Error('Unknown Doodle pose');
}

export class Player {
    constructor() {
        this.mood = 'sleep';
        this.since = 0;
        this.shot = null;
        this.thinking = false;
        this.pausedAt = null;
    }

    setMood(name, now) {
        check(name);
        if (name !== this.mood) {
            this.mood = name;
            this.since = now;
        }
    }

    play(name, now, priority = PRIORITY.reaction, speed = 1) {
        check(name);
        if (!Number.isFinite(speed) || speed <= 0)
            throw new Error('Invalid playback speed');
        if (this.shot && priority < this.shot.priority)
            return false;
        if (this.shot?.name === name && priority === this.shot.priority)
            return false;
        this.shot = {name, priority, start: now, speed};
        return true;
    }

    pause(now) {
        this.pausedAt ??= now;
    }

    resume(now) {
        if (this.pausedAt === null)
            return;
        const delta = now - this.pausedAt;
        this.since += delta;
        if (this.shot)
            this.shot.start += delta;
        this.pausedAt = null;
    }

    reset() {
        this.shot = null;
        this.thinking = false;
        this.pausedAt = null;
    }

    sample(now) {
        now = this.pausedAt ?? now;
        const shot = this.shot;
        if (shot && now - shot.start >= duration(shot.name) / shot.speed)
            this.shot = null;
        const active = this.shot;
        const name = active?.name ?? (this.thinking ? 'think' : this.mood);
        const length = duration(name) / (active?.speed ?? 1);
        const elapsed = Math.max(0, now - (active?.start ?? this.since));
        const phase = (elapsed % length) / length;
        const frame = Math.floor(phase * 32);
        return {name, frame, phase, interval: length / 32, remaining: length - elapsed};
    }
}

function duration(name) {
    return name === 'sleep' ? 4000 : 2000;
}
